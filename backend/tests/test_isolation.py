"""사용자 사이 데이터 분리, 로그인 없는 체험 API, 시세 캐시 구간."""

from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, text

from laughtale.api.main import app
from laughtale.api.routers import auth, public
from laughtale.auth.security import hash_password
from laughtale.core.types import Bar
from laughtale.data import prices
from laughtale.db import base
from laughtale.db.base import SessionLocal
from laughtale.db.models import Asset, User

PW = "password123"


@pytest.fixture
def two(client):
    """서로 다른 사용자 둘."""
    auth._FAILS.clear()
    out = []
    for name in ("own_a", "own_b"):
        with SessionLocal() as db:
            if not db.scalar(select(User).where(User.username == name)):
                db.add(User(username=name, password_hash=hash_password(PW)))
                db.commit()
        c = TestClient(app)
        assert c.post("/api/auth/login", json={"username": name, "password": PW}).status_code == 200
        out.append(c)
    return out


def deposit(c, currency="KRW", name="비상금 통장"):
    return c.post("/api/assets", json={"provider": "manual", "symbol": f"manual:{name}", "name": name,
                                       "asset_class": "cash", "currency": currency})


def test_manual_assets_are_private(two):
    a, b = two
    mine, theirs = deposit(a).json(), deposit(b, "USD").json()
    assert mine["id"] != theirs["id"] and theirs["currency"] == "USD"  # 앞사람 통화를 따라가지 않음
    assert deposit(a).json()["id"] == mine["id"]
    assert deposit(a, "USD").status_code == 409
    acc = b.post("/api/accounts", json={"name": "b", "broker": "manual", "account_type": "general"}).json()["id"]
    tx = {"account_id": acc, "asset_id": mine["id"], "trade_date": "2026-01-05", "kind": "buy", "quantity": 1, "price": 1}
    assert b.post("/api/transactions", json=tx).status_code == 404  # 남의 자산 번호로 이름을 볼 수 없음
    assert b.post("/api/watchlist", json={"asset_id": mine["id"]}).status_code == 404
    entry = {"entry_date": "2026-01-05", "title": "t", "asset_id": mine["id"]}
    assert b.post("/api/records/journal", json=entry).status_code == 404
    own = b.post("/api/records/journal", json={**entry, "asset_id": None}).json()["id"]
    assert b.put(f"/api/records/journal/{own}", json=entry).status_code == 404


def test_other_users_rows_are_hidden(two):
    a, b = two
    acc = a.post("/api/accounts", json={"name": "a", "broker": "manual", "account_type": "general"}).json()["id"]
    aid = deposit(a).json()["id"]
    tx = {"account_id": acc, "asset_id": aid, "trade_date": "2026-01-05", "kind": "buy", "quantity": 1, "price": 1000}
    tid = a.post("/api/transactions", json=tx).json()["id"]
    page = {"title": "t", "asof": "2026-01-05", "lead": "x"}
    r = a.post("/api/records/poneglyph", json={"page": page})
    assert r.status_code == 201, r.text
    rec = r.json()["id"]
    for path in (f"/api/accounts/{acc}", f"/api/transactions/{tid}", f"/api/records/poneglyph/{rec}"):
        assert b.delete(path).status_code == 404, path
    assert b.get(f"/api/records/poneglyph/{rec}").status_code == 404
    assert b.post("/api/transactions", json=tx).status_code == 404
    assert all(t["account_id"] != acc for t in b.get("/api/records/export").json()["transactions"])
    assert a.delete(f"/api/records/poneglyph/{rec}").status_code == 204
    assert a.get(f"/api/records/poneglyph/{rec}").status_code == 404


def test_long_name_paste(two):
    a, _ = two
    r = a.post("/api/watch/import", json={"items": [{"group": "긴 이름", "line": "아주 긴 이름의 비상장 회사 " * 5}]})
    assert r.status_code == 200 and r.json()["added"] == 1


def test_delete_account_removes_manual_assets(client):
    with SessionLocal() as db:
        u = User(username="own_bye", password_hash=hash_password(PW))
        db.add(u)
        db.commit()
        uid = u.id
    c = TestClient(app)
    c.post("/api/auth/login", json={"username": "own_bye", "password": PW})
    aid = deposit(c).json()["id"]
    acc = c.post("/api/accounts", json={"name": "x", "broker": "manual", "account_type": "general"}).json()["id"]
    tx = {"account_id": acc, "asset_id": aid, "trade_date": "2026-01-05", "kind": "buy", "quantity": 1, "price": 1000}
    assert c.post("/api/transactions", json=tx).status_code == 201
    c.post("/api/records/journal", json={"entry_date": "2026-01-05", "title": "t", "asset_id": aid})
    assert c.post("/api/auth/delete", json={"password": PW}).status_code == 204
    with SessionLocal() as db:
        assert not db.scalars(select(Asset).where(Asset.owner_id == uid)).all()


def test_public_whatif(client, monkeypatch):
    public._HITS.clear()
    public._CACHE.clear()
    calls = []

    def fake(db, keys, buy_date, amount, base):
        calls.append(keys)
        return {"buy_date": buy_date.isoformat(), "amount": amount, "base": base, "total_in": amount, "total_now": amount * 2,
                "notes": [], "series": [], "rows": [{
                    "key": keys[0], "name": "S&P500", "currency": "USD", "bought": buy_date.isoformat(), "value": amount * 2,
                    "return": 1.0, "local_return": 0.8, "fx_effect": 0.1, "cagr": 0.1, "mdd": -0.1, "from_peak": 0.0, "years": 5}]}

    monkeypatch.setattr(public, "whatif", fake)
    anon = TestClient(app)
    body = {"keys": ["yahoo:SPY"], "buy_date": "2020-03-23", "amount": 1_000_000}
    assert "yahoo:SPY" in {o["key"] for o in anon.get("/api/public/whatif/options").json()}
    r = anon.post("/api/public/whatif", json=body)
    assert r.status_code == 200 and r.json()["page"]["title"] == "그때 샀다면"
    anon.post("/api/public/whatif", json=body)
    assert len(calls) == 1  # 같은 조건은 다시 계산하지 않음
    for bad in ({"keys": ["yahoo:XYZ"]}, {"buy_date": date.today().isoformat()}, {"buy_date": "1990-01-01"}, {"amount": 1}):
        assert anon.post("/api/public/whatif", json={**body, **bad}).status_code == 422, bad
    codes = [anon.post("/api/public/whatif", json={**body, "amount": 20_000 + i}).status_code for i in range(public.MAX_HITS)]
    assert codes[0] == 200 and codes[-1] == 429


class FakeProvider:
    """2020-01-06 상장, 매일 1. 요청한 구간을 기록."""

    def __init__(self):
        self.asked = []

    def daily_bars(self, symbol, start, end):
        self.asked.append((start, end))
        d, out = max(start, date(2020, 1, 6)), []
        while d <= end:
            out.append(Bar(date=d, open=1, high=1, low=1, close=1, volume=0))
            d += timedelta(days=1)
        return out


def test_price_cache_has_no_hole_and_no_refetch(client, monkeypatch):
    p = FakeProvider()
    monkeypatch.setattr(prices, "get_provider", lambda _: p)
    d = date
    with SessionLocal() as db:
        prices.get_bars(db, "fake", "HOLE", d(2021, 1, 1), d(2021, 2, 1))
        prices.get_bars(db, "fake", "HOLE", d(2020, 3, 1), d(2020, 4, 1))  # 앞쪽만 요청해도 사이를 이어 받음
        assert len(prices.get_bars(db, "fake", "HOLE", d(2020, 3, 1), d(2021, 2, 1))) == (d(2021, 2, 1) - d(2020, 3, 1)).days + 1
        prices.get_bars(db, "fake", "HOLE", d(2019, 1, 1), d(2021, 2, 1))
        n = len(p.asked)
        prices.get_bars(db, "fake", "HOLE", d(2019, 1, 1), d(2021, 2, 1))
        # 상장 전 구간 때문에 처음부터 다시 받지 않음 (끝부분 확인만 허용)
        assert all(s >= d(2021, 2, 1) for s, _ in p.asked[n:])


def test_migration_splits_shared_manual_asset(tmp_path, monkeypatch):
    from importlib.resources import files

    from alembic import command
    from alembic.config import Config

    eng = create_engine(f"sqlite:///{(tmp_path / 'm.db').as_posix()}")
    monkeypatch.setattr(base, "engine", eng)
    cfg = Config()
    cfg.set_main_option("script_location", str(files("laughtale.db") / "migrations"))
    with eng.connect() as c, base.migration_guard(c):
        cfg.attributes["connection"] = c
        command.upgrade(cfg, "0008")
        c.commit()
    with eng.begin() as c:
        for i in (1, 2):
            c.execute(text("insert into users(id,username,password_hash,is_admin,is_active,created_at) "
                           "values(:i,:n,'x',0,1,'2026-01-01')"), {"i": i, "n": f"u{i}"})
        c.execute(text("insert into assets(id,symbol,name,asset_class,market,currency,provider) values"
                       "(1,'manual:예금','예금','cash','OTC','KRW','manual'),(2,'SPY','SPY','etf','US','USD','yahoo')"))
        for i in (1, 2):
            for a in (1, 2):
                c.execute(text("insert into watch_items(user_id,asset_id,group_name,position,memo,created_at) "
                               "values(:u,:a,'g',0,'','2026-01-01')"), {"u": i, "a": a})
    base.init_db()
    with eng.connect() as c:
        got = c.execute(text("select w.user_id, a.owner_id, a.provider from watch_items w join assets a on a.id = w.asset_id "
                             "order by w.user_id, a.provider")).fetchall()
        assert [tuple(r) for r in got] == [(1, 1, "manual"), (1, 0, "yahoo"), (2, 2, "manual"), (2, 0, "yahoo")]


def test_shared_asset_uses_catalog_name(client):
    """공용 종목에 적은 개인 메모성 이름이 다른 사용자 검색에 나오지 않음."""
    client.post("/api/auth/signup", json={"username": "own_name", "password": "password123", "email": "own_name@example.com", "agree": True})
    a = client.post("/api/assets", json={"provider": "yahoo", "symbol": "RKLB", "name": "내 비밀 메모", "asset_class": "equity", "currency": "USD"})
    assert a.status_code == 200 and a.json()["name"] == "로켓랩"
