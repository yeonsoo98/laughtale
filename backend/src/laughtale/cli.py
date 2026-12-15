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


if __name__ == "__main__":
    app()
