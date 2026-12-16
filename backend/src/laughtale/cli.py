"""관리 명령. 예: `uv run laughtale create-user yeonsoo --admin`"""

import getpass

import typer
from sqlalchemy import select

from laughtale.core.logging import setup_logging

app = typer.Typer(no_args_is_help=True)


@app.command()
def create_user(username: str, admin: bool = False, password: str = typer.Option(None)):
    """사용자 생성. 비밀번호를 생략하면 입력 프롬프트."""
    from laughtale.auth.security import hash_password
    from laughtale.db.base import SessionLocal, init_db
    from laughtale.db.models import User

    init_db()
    pw = password or getpass.getpass("비밀번호: ")
    if len(pw) < 8:
        raise typer.BadParameter("비밀번호는 8자 이상")
    with SessionLocal() as db:
        if db.scalar(select(User).where(User.username == username)):
            raise typer.BadParameter("이미 있는 아이디")
        db.add(User(username=username, password_hash=hash_password(pw), is_admin=admin))
        db.commit()
    typer.echo(f"생성 완료: {username}")


@app.command()
def set_plan(username: str, plan: str, months: int = typer.Option(None, help="비우면 기한 없음")):
    """이용권 직접 부여, 해제 (free | pro). 결제 연동 전, 시험 사용자용."""
    from datetime import UTC, datetime, timedelta

    from laughtale.billing.plans import FREE, PRO
    from laughtale.db.base import SessionLocal, init_db
    from laughtale.db.models import User

    if plan not in (FREE, PRO):
        raise typer.BadParameter("free 또는 pro")
    if months is not None and months < 1:
        raise typer.BadParameter("months 는 1 이상")
    init_db()
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.username == username))
        if not user:
            raise typer.BadParameter("없는 아이디")
        user.plan = plan
        user.plan_until = datetime.now(UTC) + timedelta(days=31 * months) if plan == PRO and months else None
        db.commit()
    typer.echo(f"변경 완료: {username} {plan}")


@app.command()
def scheduler():
    """시세 갱신 스케줄러 실행."""
    from laughtale.scheduler.jobs import run

    setup_logging()
    run()


@app.command()
def refresh():
    """시세 캐시 1회 갱신."""
    from laughtale.db.base import init_db
    from laughtale.scheduler.jobs import refresh_prices

    setup_logging()
    init_db()
    refresh_prices()


@app.command()
def backup(dest: str = typer.Option(None, help="저장 폴더 (기본 LT_BACKUP_DIR)"),
           prices: bool = typer.Option(False, help="시세 캐시도 포함")):
    """DB 백업 (JSON gzip). 최근 LT_BACKUP_KEEP 개만 보관."""
    from pathlib import Path

    from laughtale.db.backup import backup as run_backup
    from laughtale.db.base import init_db

    init_db()  # 코드만 새로 받은 예전 DB 도 최신 스키마로 맞춘 뒤 백업
    typer.echo(f"백업 완료: {run_backup(Path(dest) if dest else None, include_prices=prices)}")


@app.command()
def restore(path: str):
    """백업 파일을 빈 DB 에 복원."""
    from pathlib import Path

    from laughtale.db.backup import restore as run_restore

    for k, v in run_restore(Path(path)).items():
        typer.echo(f"{k}: {v}")


if __name__ == "__main__":
    app()
