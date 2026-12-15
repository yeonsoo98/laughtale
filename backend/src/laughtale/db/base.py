from collections.abc import Iterator
from datetime import UTC, datetime

from sqlalchemy import DateTime, create_engine, event
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from laughtale.core.config import get_settings


class Base(DeclarativeBase):
    pass


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC)
    )


def _make_engine():
    url = get_settings().database_url
    if url.startswith("sqlite"):
        from pathlib import Path

        Path(url.removeprefix("sqlite:///")).parent.mkdir(parents=True, exist_ok=True)
        eng = create_engine(url, connect_args={"check_same_thread": False})

        @event.listens_for(eng, "connect")
        def _sqlite_pragmas(dbapi_conn, _):
            dbapi_conn.execute("PRAGMA foreign_keys=ON")  # SQLite 는 외래키를 켜야 함
            dbapi_conn.execute("PRAGMA journal_mode=WAL")  # 읽기와 쓰기가 서로 막지 않게
            dbapi_conn.execute("PRAGMA busy_timeout=5000")

        return eng
    return create_engine(url, pool_pre_ping=True)


engine = _make_engine()
SessionLocal = sessionmaker(engine, expire_on_commit=False)


def get_session() -> Iterator[Session]:
    with SessionLocal() as s:
        yield s


BASELINE = "0001"  # create_all 시절 스키마와 같은 첫 마이그레이션


def init_db() -> None:
    """스키마를 최신으로 (Alembic upgrade head).

    create_all 로 만들어진 예전 DB(테이블은 있고 alembic_version 은 없음)는 기준선으로 표시한 뒤 올림.
    """
    from importlib.resources import files

    from alembic import command
    from alembic.config import Config
    from sqlalchemy import inspect

    cfg = Config()
    cfg.set_main_option("script_location", str(files("laughtale.db") / "migrations"))
    with engine.begin() as conn:
        cfg.attributes["connection"] = conn
        tables = set(inspect(conn).get_table_names())
        if "users" in tables and "alembic_version" not in tables:
            command.stamp(cfg, BASELINE)
        command.upgrade(cfg, "head")
