"""수익률 추이(TWR), 거래 수정, 관심 종목, 백업 복원, 스케줄러 대상."""

from datetime import date

import pytest

from laughtale.db.models import Transaction
from laughtale.modules.portfolio.history import portfolio_history

D = lambda d: date(2026, 1, d)


def tx(i, d, kind, q=0.0, p=0.0, fx=1.0, aid=1, **kw):
    return Transaction(id=i, account_id=1, asset_id=aid, trade_date=D(d), kind=kind, quantity=q, price=p,
                       fx_rate=fx, fee=0.0, tax=0.0, amount=kw.get("amount", 0.0))


def test_twr_ignores_contributions():
    closes = {1: {D(1): 100, D(2): 110, D(3): 121, D(4): 133.1}}
    txs = [tx(1, 1, "buy", 10, 100), tx(2, 3, "buy", 10, 121)]
    h = portfolio_history(txs, {1: "KRW"}, closes, {}, end=D(4))
    f = h.frame
    assert list(f["value"].round(2)) == [1000, 1100, 2420, 2662]
    assert f["invested"].iloc[-1] == pytest.approx(2210)
    assert f["index"].iloc[-1] == pytest.approx(133.1)  # 매일 10% → 1.1^3
    assert h.returns["전체"] == pytest.approx(33.1)
    assert h.returns["1개월"] is None  # 기록이 4일뿐


def test_twr_full_sell_and_dividend():
    closes = {1: {D(1): 100, D(2): 110}}
    txs = [tx(1, 1, "buy", 10, 100), tx(2, 2, "dividend", amount=50), tx(3, 2, "sell", 10, 110)]
    h = portfolio_history(txs, {1: "KRW"}, closes, {}, end=D(3))
    # 2일: 평가 0, 들어온 돈 -(1100 + 50) → (0 + 1150) / 1000 - 1 = 15%
    assert h.frame["index"].iloc[1] == pytest.approx(115)
    assert h.frame["index"].iloc[2] == pytest.approx(115)  # 다 판 뒤에는 변화 없음


def test_history_fx_and_manual_assets():
    closes = {1: {D(1): 10, D(2): 10}}
    fx = {"USD": {D(1): 1000, D(2): 1100}}
    txs = [tx(1, 1, "buy", 1, 10, fx=1000), tx(2, 1, "buy", 1, 500, aid=2), tx(3, 2, "price", p=600, aid=2)]
    h = portfolio_history(txs, {1: "USD", 2: "KRW"}, closes, fx, end=D(2))
    assert h.frame["value"].iloc[0] == pytest.approx(10_000 + 500)
    assert h.frame["value"].iloc[1] == pytest.approx(11_000 + 600)  # 환율 상승 + 수동 평가가 갱신


def test_history_before_first_close_uses_trade_price():
    h = portfolio_history([tx(1, 1, "buy", 2, 50)], {1: "KRW"}, {1: {D(3): 60}}, {}, end=D(3))
    assert list(h.frame["value"]) == [100, 100, 120]


# ---------- API ----------
@pytest.fixture
def api(client, monkeypatch):
    from laughtale.api.routers import accounts
    from laughtale.modules.portfolio import valuation

    monkeypatch.setattr(accounts, "fx_to_krw", lambda db, c, on=None: 1.0 if c == "KRW" else 1300.0 + on.day)
    monkeypatch.setattr(valuation, "last_price", lambda db, a: None)
    monkeypatch.setattr(valuation, "_closes", lambda db, p, s, start: {})
    from tests.test_portfolio_api import login
    login(client, "edit_user")
    return client


def test_edit_transaction(api):
    from tests.test_portfolio_api import asset

    a1 = api.post("/api/accounts", json={"name": "A", "account_type": "general"}).json()["id"]
    a2 = api.post("/api/accounts", json={"name": "B", "account_type": "isa"}).json()["id"]
    spy = asset(api, "yahoo", "SPY", "etf", "USD")
    t = api.post("/api/transactions", json={"account_id": a1, "asset_id": spy, "trade_date": "2026-01-05",
                                            "kind": "buy", "quantity": 2, "price": 600}).json()
    assert t["fx_rate"] == 1305
    body = {"account_id": a1, "asset_id": spy, "trade_date": "2026-01-05", "kind": "buy", "quantity": 3, "price": 610}
    r = api.put(f"/api/transactions/{t['id']}", json=body).json()
    assert r["quantity"] == 3 and r["fx_rate"] == 1305  # 날짜 그대로 → 환율 유지
    r = api.put(f"/api/transactions/{t['id']}", json={**body, "trade_date": "2026-01-09"}).json()
    assert r["fx_rate"] == 1309  # 날짜 바뀜 → 새 환율
    api.post("/api/transactions", json={"account_id": a1, "asset_id": spy, "trade_date": "2026-02-01",
                                        "kind": "sell", "quantity": 3, "price": 650})
    # 매수를 다른 계좌로 옮기면 A 계좌 매도가 보유보다 많아짐 → 거부, 원상태 유지
    assert api.put(f"/api/transactions/{t['id']}", json={**body, "account_id": a2}).status_code == 422
    assert {x["account"] for x in api.get("/api/transactions").json()} == {"A"}


def test_watchlist(api):
    from tests.test_portfolio_api import asset

    k = asset(api, "krx", "069500", "etf", "KRW")
    w = api.post("/api/watchlist", json={"asset_id": k, "memo": "지수"})
    assert w.status_code == 201
    assert api.post("/api/watchlist", json={"asset_id": k}).status_code == 409
    assert [x["asset"]["symbol"] for x in api.get("/api/watchlist").json()] == ["069500"]
    assert api.delete(f"/api/watchlist/{w.json()['id']}").status_code == 204


def test_scheduler_targets(api):
    from laughtale.db.base import SessionLocal
    from laughtale.scheduler.jobs import targets
    from tests.test_portfolio_api import asset

    a = api.post("/api/accounts", json={"name": "T", "account_type": "general"}).json()["id"]
    tlt = asset(api, "yahoo", "TLT", "etf", "USD")
    dep = asset(api, "manual", "manual:예금", "cash", "KRW")
    for aid in (tlt, dep):
        api.post("/api/transactions", json={"account_id": a, "asset_id": aid, "trade_date": "2026-01-05",
                                            "kind": "buy", "quantity": 1, "price": 90})
    api.post("/api/watchlist", json={"asset_id": asset(api, "upbit", "KRW-ETH", "crypto", "KRW")})
    with SessionLocal() as db:
        t = targets(db)
    assert {("yahoo", "TLT"), ("yahoo", "USDKRW=X"), ("upbit", "KRW-ETH")} <= set(t)
    assert not any(p == "manual" for p, _ in t)


def test_backup_restore_roundtrip(api, tmp_path, monkeypatch):
    from sqlalchemy import create_engine, func, select

    import laughtale.db.backup as bk
    from laughtale.db import base
    from laughtale.db.models import Account, JournalEntry, User

    api.post("/api/accounts", json={"name": "백업 계좌", "account_type": "irp"})
    api.post("/api/records/journal", json={"entry_date": "2026-12-15", "title": "백업 확인", "tags": ["a"]})
    path = bk.backup(tmp_path)
    assert path.exists()
    with pytest.raises(RuntimeError, match="비어 있지 않음"):
        bk.restore(path)  # 같은 DB 에는 복원 거부

    new = create_engine(f"sqlite:///{(tmp_path / 'new.db').as_posix()}")
    monkeypatch.setattr(base, "engine", new)
    monkeypatch.setattr(bk, "engine", new)
    counts = bk.restore(path)
    assert counts["users"] >= 1
    with new.connect() as c:
        assert c.execute(select(Account.name).where(Account.name == "백업 계좌")).scalar() == "백업 계좌"
        e = c.execute(select(JournalEntry).where(JournalEntry.title == "백업 확인")).one()
        assert e.entry_date == date(2026, 12, 15) and e.tags == ["a"]
        assert c.execute(select(func.count()).select_from(User)).scalar() == counts["users"]


def test_backup_prune(tmp_path, monkeypatch):
    import laughtale.db.backup as bk

    for i in range(5):
        (tmp_path / f"laughtale_2026010{i}_000000.json.gz").write_text("x")
    bk._prune(tmp_path, 2)
    assert sorted(p.name for p in tmp_path.iterdir()) == ["laughtale_20260103_000000.json.gz",
                                                         "laughtale_20260104_000000.json.gz"]
