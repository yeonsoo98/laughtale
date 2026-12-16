"""자산배분 백테스트 엔진. 손으로 계산 가능한 가격으로 검증."""

import numpy as np
import pandas as pd
import pytest

from laughtale.modules.backtest.metrics import compute
from laughtale.modules.backtest.portfolio import simulate, to_base_currency
from laughtale.modules.backtest.strategies import Fixed


def panel(days=400, **growth):
    """자산별 일 수익률이 일정한 가격 표 (영업일)."""
    idx = pd.bdate_range("2020-01-01", periods=days)
    return pd.DataFrame({k: 100 * (1 + g) ** np.arange(days) for k, g in growth.items()}, index=idx)


def test_single_asset_equals_price_ratio():
    p = panel(A=0.001)
    r = simulate(p, Fixed({"A": 1.0}), rebalance="none", fee_rate=0.0)
    start = r.index.index[0]
    assert r.index.iloc[-1] == pytest.approx(p["A"].iloc[-1] / p["A"].loc[start])


def test_buy_and_hold_vs_rebalanced():
    p = panel(A=0.002, B=0.0)
    hold = simulate(p, Fixed({"A": 0.5, "B": 0.5}), rebalance="none", fee_rate=0.0)
    s = hold.index.index[0]
    expect = 0.5 * p["A"].iloc[-1] / p["A"].loc[s] + 0.5
    assert hold.index.iloc[-1] == pytest.approx(expect)
    reb = simulate(p, Fixed({"A": 0.5, "B": 0.5}), rebalance="monthly", fee_rate=0.0)
    assert reb.index.iloc[-1] < hold.index.iloc[-1]  # 오르는 자산을 계속 덜어내므로 덜 오름
    # 리밸런싱 다음 날 비중은 거의 50:50
    t = reb.targets[3][0]
    assert reb.targets[3][1] == {"A": 0.5, "B": 0.5} and t.day <= 7


def test_strategy_never_sees_execution_day():
    seen = []

    class Spy:
        lookback_days = 0

        def __call__(self, hist):
            seen.append(hist.index[-1])
            return {"A": 1.0}

    p = panel(A=0.001)
    r = simulate(p, Spy(), rebalance="monthly", fee_rate=0.0)
    for (exec_day, _), last_seen in zip(r.targets, seen, strict=True):
        assert last_seen < exec_day


def test_fees_reduce_returns():
    p = panel(A=0.001, B=0.0005)
    free = simulate(p, Fixed({"A": 0.5, "B": 0.5}), fee_rate=0.0)
    paid = simulate(p, Fixed({"A": 0.5, "B": 0.5}), fee_rate=0.01)
    assert paid.index.iloc[-1] < free.index.iloc[-1] and paid.fees > 0


def test_contributions_do_not_change_time_weighted_index():
    p = panel(A=0.001)
    a = simulate(p, Fixed({"A": 1.0}), rebalance="none", fee_rate=0.0, monthly=0.0)
    b = simulate(p, Fixed({"A": 1.0}), rebalance="none", fee_rate=0.0, monthly=1_000_000)
    assert b.index.iloc[-1] == pytest.approx(a.index.iloc[-1])
    months = len({(d.year, d.month) for d in b.value.index}) - 1
    assert b.contributed.iloc[-1] == pytest.approx(10_000_000 + 1_000_000 * months)
    assert b.value.iloc[-1] > a.value.iloc[-1]


def test_metrics_known_series():
    idx = pd.date_range("2020-01-01", "2022-01-01", freq="D")
    s = pd.Series(1.1 ** ((idx - idx[0]).days / 365.25), index=idx)
    m = compute(s)
    assert m.cagr == pytest.approx(0.10, abs=1e-6) and m.mdd == pytest.approx(0.0)
    dd = pd.Series([1.0, 1.2, 0.9, 1.0, 1.25], index=pd.date_range("2021-01-01", periods=5, freq="D"))
    m = compute(dd)
    assert m.mdd == pytest.approx(0.9 / 1.2 - 1) and m.mdd_peak == "2021-01-02" and m.mdd_recovery == "2021-01-05"
    assert m.longest_underwater_days == 3


def test_base_currency_conversion():
    idx = pd.bdate_range("2021-01-04", periods=3)
    spy = pd.Series([100.0, 110.0, 120.0], index=idx)
    kodex = pd.Series([10_000.0, 10_000.0, 10_000.0], index=idx)
    fx = pd.Series([1000.0, 1100.0, 1200.0], index=idx)
    krw = to_base_currency({"SPY": spy, "K": kodex}, {"SPY": "USD", "K": "KRW"}, fx, "KRW")
    assert list(krw["SPY"]) == [100_000, 121_000, 144_000]
    usd = to_base_currency({"SPY": spy, "K": kodex}, {"SPY": "USD", "K": "KRW"}, fx, "USD")
    assert usd["K"].iloc[1] == pytest.approx(10_000 / 1100)


# ---------- 서비스, API (가짜 가격) ----------


def test_total_return_backfills_old_cache(monkeypatch):
    from datetime import date as _d

    from laughtale.core.types import Bar
    from laughtale.data import prices
    from laughtale.db.base import SessionLocal, init_db

    calls = []

    class Fake:
        def daily_bars(self, symbol, start, end):
            calls.append((start, end))
            return [Bar(date=_d(2024, 1, d), open=1, high=1, low=1, close=10, volume=0, adj_close=9.5) for d in (2, 3)]

    init_db()
    prices._store("yahoo", "ZZTR", [Bar(date=_d(2024, 1, d), open=1, high=1, low=1, close=10, volume=0) for d in (2, 3)])
    monkeypatch.setattr(prices, "get_provider", lambda n: Fake())
    with SessionLocal() as db:
        rows, adjusted = prices.get_total_return(db, "yahoo", "ZZTR", _d(2024, 1, 2), _d(2024, 1, 3))
        assert adjusted and [v for _, v in rows] == [9.5, 9.5]
        calls.clear()
        rows, adjusted = prices.get_total_return(db, "yahoo", "ZZTR", _d(2024, 1, 2), _d(2024, 1, 3))
        assert adjusted and all(c == (_d(2024, 1, 3), _d(2024, 1, 3)) for c in calls)  # 두 번째는 다시 받지 않음 (당일 갱신만)


def test_remove_spikes_keeps_trends():
    from laughtale.data.clean import remove_spikes

    idx = pd.bdate_range("2024-01-01", periods=8)
    s = pd.Series([1000, 1001, 1100, 1002, 1003, 1080, 1082, 1081], index=idx, dtype=float)
    out, n = remove_spikes(s)
    assert n == 1 and out.iloc[2] == pytest.approx(1001.5)  # 하루만 튐 → 보정
    assert out.iloc[5] == 1080  # 다음날도 유지된 움직임 → 그대로


def test_weekly_vol_ignores_daily_noise():
    idx = pd.bdate_range("2020-01-01", periods=520)
    smooth = pd.Series(1.0003 ** np.arange(520), index=idx)
    noisy = smooth * np.where(np.arange(520) % 2 == 0, 1.01, 1.0)  # 하루걸러 1% 튀는 잡음
    assert compute(noisy).vol < 0.12  # 일별이었으면 약 16%


def test_watch_groups(client):
    from tests.test_portfolio_api import login

    login(client, "wg_user")
    groups = {g["id"] for g in client.get("/api/watchlist/groups").json()}
    assert {"us_tech", "kr_large", "new_listings", "multi_asset"} <= groups
    assert client.post("/api/watchlist/groups/new_listings").json() == {"added": 2}
    assert client.post("/api/watchlist/groups/new_listings").json() == {"added": 0}  # 중복 없음
    assert sorted(w["asset"]["symbol"] for w in client.get("/api/watchlist").json()) == ["ANT", "SPCX"]  # 2026 상장 종목은 티커로
