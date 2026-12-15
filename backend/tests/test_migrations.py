"""마이그레이션이 기존 데이터를 지우지 않는지 (SQLite 표 재생성 + 외래키 CASCADE 사고 재발 방지)."""

from importlib.resources import files

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, event, text

from laughtale.db import base

ROWS = [
    "insert into users(id,username,password_hash,is_admin,is_active,created_at) values(1,'u','x',0,1,'2026-01-01')",
    "insert into accounts(id,user_id,name,broker,account_type,base_currency,created_at) values(1,1,'a','toss','general','KRW','2026-01-01')",
    "insert into assets(id,symbol,name,asset_class,market,currency,provider) values(1,'SPY','','etf','US','USD','yahoo')",
    ("insert into transactions(id,account_id,asset_id,trade_date,kind,quantity,price,amount,fx_rate,fee,tax,memo,created_at)"
     " values(1,1,1,'2026-01-01','buy',1,1,0,1,0,0,'','2026-01-01')"),
    ("insert into journal_entries(id,user_id,entry_date,kind,title,body,tags,author,created_at)"
     " values(1,1,'2026-01-01','note','t','','[]','user','2026-01-01')"),
    "insert into price_bars(id,provider,symbol,date,open,high,low,close,volume) values(1,'yahoo','SPY','2026-01-02',1,1,1,1,0)",
    "insert into poneglyph_records(id,user_id,kind,title,asof,spec,created_at) values(1,1,'portfolio','t','2026-01-01','{}','2026-01-01')",
]
TABLES = ["users", "accounts", "assets", "transactions", "journal_entries", "poneglyph_records", "price_bars"]


def test_upgrade_from_baseline_keeps_rows(tmp_path, monkeypatch):
    eng = create_engine(f"sqlite:///{(tmp_path / 'm.db').as_posix()}")

    @event.listens_for(eng, "connect")
    def _fk(dbapi_conn, _):  # 운영과 같은 조건: 외래키 켜짐
        dbapi_conn.execute("PRAGMA foreign_keys=ON")

    monkeypatch.setattr(base, "engine", eng)
    cfg = Config()
    cfg.set_main_option("script_location", str(files("laughtale.db") / "migrations"))
    with eng.connect() as c, base.migration_guard(c):
        cfg.attributes["connection"] = c
        command.upgrade(cfg, base.BASELINE)
        c.commit()
    with eng.begin() as c:
        for sql in ROWS:
            c.execute(text(sql))
    base.init_db()  # head 까지
    with eng.connect() as c:
        assert c.execute(text("select version_num from alembic_version")).scalar() != base.BASELINE
        for t in TABLES:
            assert c.execute(text(f"select count(*) from {t}")).scalar() == 1, t
        assert c.exec_driver_sql("PRAGMA foreign_keys").scalar() == 1
