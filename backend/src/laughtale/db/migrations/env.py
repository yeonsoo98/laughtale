"""Alembic 환경. DB 주소는 laughtale 설정(LT_DATABASE_URL)을 그대로 씀."""

from alembic import context

from laughtale.db import models  # noqa: F401  (테이블 등록)
from laughtale.db.base import Base, engine, migration_guard

target_metadata = Base.metadata


def run_migrations_online() -> None:
    conn = context.config.attributes.get("connection")
    if conn is not None:  # init_db 에서 연결을 넘겨준 경우
        _run(conn)
        return
    with engine.connect() as conn, migration_guard(conn):  # alembic 명령으로 직접 돌릴 때도 같은 보호
        _run(conn)
        conn.commit()


def _run(conn) -> None:
    context.configure(
        connection=conn, target_metadata=target_metadata,
        render_as_batch=True,  # SQLite 는 ALTER 가 제한적이라 테이블 재생성 방식으로
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    raise SystemExit("오프라인 모드는 쓰지 않음")
run_migrations_online()
