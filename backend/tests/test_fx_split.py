"""수익을 가격 몫과 환율 몫으로 나누기. 손으로 검산한 값."""

from datetime import date

import pandas as pd
import pytest

from laughtale.core.returns import split_fx
from laughtale.core.types import Bar
from laughtale.db.models import Transaction
from laughtale.modules.portfolio.service import build_positions, value_positions


def test_hand_checked_split():
    # 100만원을 환율 1,300원에 → 769.23달러. 주가 +10% → 846.15달러. 지금 환율 1,400원
    usd = 1_000_000 / 1300
    price, fx = split_fx(1.0, usd, 1_000_000, usd * 1.1, 1400)
    assert price == pytest.approx(100_000)  # 76.92달러 x 1,300원
    assert fx == pytest.approx(usd * 1.1 * 100)  # 846.15달러 x 100원 = 84,615원
    assert price + fx == pytest.approx(usd * 1.1 * 1400 - 1_000_000)  # 원화 손익 184,615원


def test_split_zero_and_krw():
    assert split_fx(0, 0, 0, 10, 1300) == (0.0, 0.0)
    price, fx = split_fx(10, 1000, 1000, 120, 1.0)  # 원화 자산: 환율 1 → 환율 몫 0
    assert price == pytest.approx(200) and fx == 0


def test_holdings_carry_split():
    t = [Transaction(id=1, account_id=1, asset_id=1, kind="buy", trade_date=date(2026, 1, 2), quantity=10, price=100, fee=0, fx_rate=1300),
         Transaction(id=2, account_id=1, asset_id=1, kind="buy", trade_date=date(2026, 3, 2), quantity=10, price=120, fee=0, fx_rate=1400)]
    h = value_positions(build_positions(t), {1: 130.0}, {1: 1450.0})[0]
    # 원가 2,200달러, 원화 2,980,000원 → 평균 환율 1,354.55. 지금 2,600달러 x 1,450 = 3,770,000
    f0 = 2_980_000 / 2_200
    assert h.price_effect_krw == pytest.approx(400 * f0)
    assert h.fx_effect_krw == pytest.approx(2_600 * (1450 - f0))
    assert h.price_effect_krw + h.fx_effect_krw == pytest.approx(h.pnl_krw)


def test_fx_hedge_api(client, monkeypatch):
    import laughtale.api.routers.learn as L
    days = pd.bdate_range("2015-01-01", "2026-12-17")
    usd = pd.Series([100 * 1.0003 ** i for i in range(len(days))], index=days)
    fx = pd.Series(1100 + 300 * (pd.Series(range(len(days)), index=days) / len(days)), index=days)

    def fake(db, keys, start, end, base):
        s = usd if base == "USD" else usd * fx
        return pd.DataFrame({keys[0]: s}), ["메모"]
    monkeypatch.setattr(L, "load_panel", fake)
    r = client.get("/api/public/fx/hedge").json()
    assert [x["years"] for x in r["rows"]] == [1, 3, 5, 10]
    one = r["rows"][-1]
    assert (1 + one["krw"]) == pytest.approx((1 + one["usd"]) * (1 + one["fx"]))
    assert client.get("/api/public/fx/hedge?symbol=yahoo:TSLA").status_code == 422


def test_premium_api(client, monkeypatch):
    import laughtale.api.routers.learn as L
    d0 = date(2026, 1, 5)
    rng = pd.date_range(d0, periods=10).date

    def fake(db, provider, symbol, start, end=None):
        if provider == "datagokr":
            return []
        v = {"upbit": 140_000_000.0, "coinbase": 100_000.0, "yahoo": 1_350.0}[provider]
        return [Bar(date=d, open=v, high=v, low=v, close=v, volume=0) for d in rng]
    monkeypatch.setattr(L, "get_bars", fake)
    assert client.get("/api/macro/premium").status_code in (200, 401)
    client.post("/api/auth/login", json={"username": "tester", "password": "password123"})
    r = client.get("/api/macro/premium").json()
    btc = next(p for p in r["pairs"] if p["key"] == "BTC")
    assert len(btc["rows"]) == 10  # 마지막 날은 다음 날 환율이 없어 3일 안의 직전 값 (주말과 같은 처리)
    assert btc["summary"]["last"]["premium"] == pytest.approx(140 / 135 - 1)
    gold = next(p for p in r["pairs"] if p["key"] == "GOLD")
    assert gold["rows"] == [] and "공공데이터포털" in gold["unavailable"]
