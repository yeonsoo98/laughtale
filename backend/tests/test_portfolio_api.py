"""계좌, 거래, CSV, 한 장 요약, 기록 API. 시세와 환율은 고정값으로 대체 (네트워크 없음)."""

import pytest

from laughtale.auth.security import hash_password
from laughtale.db.base import SessionLocal
from laughtale.db.models import User
from laughtale.modules.portfolio import valuation

PRICES = {"SPY": 700.0, "069500": 80000.0, "KRW-BTC": 60_000_000.0}


@pytest.fixture(autouse=True)
def fake_market(monkeypatch):
    monkeypatch.setattr(valuation, "last_price", lambda db, a: PRICES.get(a.symbol))
    monkeypatch.setattr(valuation, "fx_to_krw", lambda db, c, on=None: 1.0 if c == "KRW" else 1400.0)
    monkeypatch.setattr(valuation, "_closes", lambda db, p, s, start: {})  # 과거 시세 없음 → 거래가로
    from laughtale.api.routers import accounts
    monkeypatch.setattr(accounts, "fx_to_krw", lambda db, c, on=None: 1.0 if c == "KRW" else 1350.0)


def login(client, name):
    with SessionLocal() as db:
        if not db.query(User).filter_by(username=name).first():
            db.add(User(username=name, password_hash=hash_password("password123")))
            db.commit()
    client.cookies.clear()
    assert client.post("/api/auth/login", json={"username": name, "password": "password123"}).status_code == 200


def asset(client, provider, symbol, cls, currency):
    r = client.post("/api/assets", json={"provider": provider, "symbol": symbol, "name": symbol,
                                         "asset_class": cls, "currency": currency})
    assert r.status_code == 200, r.text
    return r.json()["id"]


def test_portfolio_flow(client):
    login(client, "pf_user")
    acc = client.post("/api/accounts", json={"name": "토스 일반", "account_type": "general"}).json()["id"]
    isa = client.post("/api/accounts", json={"name": "ISA", "account_type": "isa"}).json()["id"]
    spy = asset(client, "yahoo", "SPY", "etf", "USD")
    k200 = asset(client, "krx", "069500", "etf", "KRW")
    r = client.post("/api/transactions", json={"account_id": acc, "asset_id": spy, "trade_date": "2026-01-05",
                                               "kind": "buy", "quantity": 2, "price": 600})
    assert r.status_code == 201 and r.json()["fx_rate"] == 1350.0  # 환율 자동
    client.post("/api/transactions", json={"account_id": isa, "asset_id": k200, "trade_date": "2026-01-06",
                                           "kind": "buy", "quantity": 10, "price": 60000})
    # 보유보다 많이 매도 → 거부
    r = client.post("/api/transactions", json={"account_id": isa, "asset_id": k200, "trade_date": "2026-02-01",
                                               "kind": "sell", "quantity": 11, "price": 70000})
    assert r.status_code == 422

    h = client.get("/api/portfolio/holdings").json()["holdings"]
    by = {x["symbol"]: x for x in h}
    assert by["SPY"]["value_krw"] == pytest.approx(2 * 700 * 1400)
    assert by["SPY"]["cost_krw"] == pytest.approx(2 * 600 * 1350)
    assert by["069500"]["value_krw"] == pytest.approx(800_000)

    page = client.get("/api/portfolio/onepage").json()
    total = 2 * 700 * 1400 + 800_000
    figs = {f["key"]: f for f in page["figures"]}
    assert figs["total"]["value"] == pytest.approx(total)
    assert page["table"]["rows"][0]["name"] == "미국 S&P500 (SPY)"  # 평가액 큰 순, 공용 종목은 내장 목록 이름
    assert [c["title"] for c in page["charts"]] == ["평가액과 투입 원금", "자산군 비중", "계좌 유형 비중"]
    assert page["insights"][0].startswith("기간 수익률")
    hist = client.get("/api/portfolio/history").json()
    assert hist["points"][0]["date"] == "2026-01-05" and hist["returns"]["전체"] is not None
    assert any("절세 계좌" in i for i in page["insights"])
    assert client.post("/api/portfolio/onepage/save").status_code == 201
    assert client.post("/api/portfolio/onepage/save").status_code == 201  # 같은 날 덮어쓰기
    assert len(client.get("/api/records/poneglyph?kind=portfolio").json()) == 1


def test_user_isolation(client):
    login(client, "iso_a")
    acc = client.post("/api/accounts", json={"name": "A 계좌", "account_type": "general"}).json()["id"]
    login(client, "iso_b")
    assert client.get("/api/accounts").json() == []
    assert client.delete(f"/api/accounts/{acc}").status_code == 404
    r = client.post("/api/transactions", json={"account_id": acc, "asset_id": 1, "trade_date": "2026-01-01",
                                               "kind": "buy", "quantity": 1, "price": 1})
    assert r.status_code == 404
    assert client.get("/api/portfolio/onepage").json()["lead"] == "보유 자산 없음"


def test_csv_import(client):
    login(client, "csv_user")
    client.post("/api/accounts", json={"name": "업비트", "account_type": "crypto"})
    good = ("date,account,kind,provider,symbol,name,asset_class,currency,quantity,price,fee\n"
            "2026-02-01,업비트,buy,upbit,KRW-BTC,비트코인,crypto,KRW,0.01,140000000,0\n"
            "2026-03-01,업비트,sell,upbit,KRW-BTC,,crypto,KRW,0.004,100000000,0\n")
    r = client.post("/api/transactions/import?dry_run=true", files={"file": ("t.csv", good.encode(), "text/csv")})
    assert r.json() == {"rows": 2, "errors": [], "saved": False}
    assert client.get("/api/transactions").json() == []  # 미리보기는 저장 안 함
    bad = good + "2026-03-02,없는계좌,buy,upbit,KRW-BTC,,crypto,KRW,1,1,\n"
    r = client.post("/api/transactions/import?dry_run=false", files={"file": ("t.csv", bad.encode(), "text/csv")})
    assert r.json()["saved"] is False and r.json()["errors"][0]["line"] == 4
    assert client.get("/api/transactions").json() == []  # 한 줄이라도 틀리면 전부 취소
    r = client.post("/api/transactions/import?dry_run=false", files={"file": ("t.csv", good.encode(), "text/csv")})
    assert r.json()["saved"] is True
    h = client.get("/api/portfolio/holdings").json()["holdings"]
    assert h[0]["quantity"] == pytest.approx(0.006)


def test_journal(client):
    login(client, "jr_user")
    r = client.post("/api/records/journal", json={"entry_date": "2026-12-15", "kind": "decision",
                                                  "title": "SPY 분할 매수 시작", "body": "환율 1340원대, 월 1회",
                                                  "tags": ["SPY", "분할매수"], "review_date": "2026-01-15"})
    assert r.status_code == 201
    eid = r.json()["id"]
    assert len(client.get("/api/records/journal?due=true").json()) == 1  # 다시 볼 날 지남
    assert len(client.get("/api/records/journal?tag=분할매수").json()) == 1
    exp = client.get("/api/records/export").json()
    assert exp["journal"][0]["title"] == "SPY 분할 매수 시작" and "password" not in str(exp)
    login(client, "jr_other")
    assert client.delete(f"/api/records/journal/{eid}").status_code == 404


def test_delete_account_and_user_cascade(client):
    from sqlalchemy import select

    from laughtale.db.models import Account, JournalEntry, Transaction

    login(client, "del_user")
    acc = client.post("/api/accounts", json={"name": "지울 계좌", "account_type": "general"}).json()["id"]
    k200 = asset(client, "krx", "069500", "etf", "KRW")
    client.post("/api/transactions", json={"account_id": acc, "asset_id": k200, "trade_date": "2026-01-06",
                                           "kind": "buy", "quantity": 1, "price": 60000})
    client.post("/api/records/journal", json={"entry_date": "2026-12-15", "title": "메모"})
    assert client.delete(f"/api/accounts/{acc}").status_code == 204
    assert client.get("/api/transactions").json() == []
    acc2 = client.post("/api/accounts", json={"name": "남는 계좌", "account_type": "general"}).json()["id"]
    client.post("/api/transactions", json={"account_id": acc2, "asset_id": k200, "trade_date": "2026-01-06",
                                           "kind": "buy", "quantity": 1, "price": 60000})
    with SessionLocal() as db:
        db.delete(db.query(User).filter_by(username="del_user").one())
        db.commit()
        assert db.scalars(select(Account).where(Account.id == acc2)).first() is None
        assert db.scalars(select(Transaction).where(Transaction.account_id == acc2)).first() is None
        assert db.scalars(select(JournalEntry).where(JournalEntry.title == "메모")).first() is None


def test_search_korean_alias_first(client, monkeypatch):
    from laughtale.data import registry

    for p in registry.list_providers():
        monkeypatch.setattr(p, "search", lambda q: [])  # 외부 검색 없이 내장 목록만
    login(client, "search_user")
    hits = client.get("/api/assets/search", params={"q": "팔란티어"}).json()
    assert hits[0]["symbol"] == "PLTR" and hits[0]["provider"] == "yahoo"
    hits = client.get("/api/assets/search", params={"q": "하이닉스"}).json()
    assert hits[0]["symbol"] == "000660"
    hits = client.get("/api/assets/search", params={"q": "삼성 전자"}).json()  # 띄어쓰기 무시
    assert hits[0]["name"] == "삼성전자"
    assert client.get("/api/assets/search", params={"q": " "}).json() == []
