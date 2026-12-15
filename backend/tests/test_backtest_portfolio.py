"""자산배분 백테스트 엔진. 손으로 계산 가능한 가격으로 검증."""

import numpy as np
import pandas as pd
import pytest

from laughtale.modules.backtest.metrics import compute
from laughtale.modules.backtest.portfolio import simulate, to_base_currency
from laughtale.modules.backtest.strategies import (
    CASH,
    DualMomentum,
    Fixed,
    InverseVol,
    Momentum,
    TrendFilter,
    from_spec,
)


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


def test_dual_momentum_picks_winner_or_safe():
    p = panel(days=600, US=0.001, INTL=0.0005, BOND=0.0001)
    w = DualMomentum(risk=["US", "INTL"], safe="BOND")(p)
    assert w == {"US": 1.0}
    falling = panel(days=600, US=-0.001, INTL=-0.002, BOND=0.0001)
    assert DualMomentum(risk=["US", "INTL"], safe="BOND")(falling) == {"BOND": 1.0}


def test_momentum_top_n_with_absolute_filter():
    p = panel(days=300, A=0.002, B=0.001, C=-0.001, D=0.0005)
    w = Momentum(universe=["A", "B", "C", "D"], top_n=3, lookback_months=6, safe=CASH)(p)
    assert set(w) == {"A", "B", "D"} and sum(w.values()) == pytest.approx(1.0)
    w2 = Momentum(universe=["C"], top_n=1, lookback_months=6, safe="A")(p)
    assert w2 == {"A": 1.0}  # 하락 중이면 안전 자산


def test_trend_filter_moves_to_safe():
    p = panel(days=300, UP=0.001, DOWN=-0.001, SAFE=0.0)
    w = TrendFilter({"UP": 0.5, "DOWN": 0.5}, sma_days=200, safe="SAFE")(p)
    assert w == {"UP": 0.5, "SAFE": 0.5}


def test_inverse_vol_prefers_calm_asset():
    rng = np.random.default_rng(0)
    idx = pd.bdate_range("2020-01-01", periods=200)
    p = pd.DataFrame({"CALM": 100 * np.cumprod(1 + rng.normal(0, 0.005, 200)),
                      "WILD": 100 * np.cumprod(1 + rng.normal(0, 0.02, 200))}, index=idx)
    w = InverseVol(["CALM", "WILD"])(p)
    assert w["CALM"] > 0.7 and sum(w.values()) == pytest.approx(1.0)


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


def test_from_spec_normalizes_percent_weights():
    s = from_spec({"kind": "fixed", "weights": {"A": 60, "B": 40}})
    assert s.weights == {"A": 0.6, "B": 0.4}
    with pytest.raises(ValueError):
        from_spec({"kind": "magic"})


# ---------- 서비스, API (가짜 가격) ----------
@pytest.fixture
def fake_prices(monkeypatch):
    from datetime import date as _d

    from laughtale.core.types import Bar
    from laughtale.modules.backtest import service

    days = pd.bdate_range("2015-01-01", "2020-12-31")
    growth = {"yahoo:SPY": 0.0004, "yahoo:AGG": 0.0001, "yahoo:EFA": 0.0002, "krx:069500": 0.0003}

    def tr(db, provider, symbol, start, end=None):
        g = growth[f"{provider}:{symbol}"]
        rows = [(d.date(), 100 * (1 + g) ** i) for i, d in enumerate(days) if start <= d.date() <= (end or _d.today())]
        return rows, provider == "yahoo"

    def bars(db, provider, symbol, start, end=None):
        assert symbol == "USDKRW=X"
        return [Bar(date=d.date(), open=1, high=1, low=1, close=1000 + i * 0.1, volume=0) for i, d in enumerate(days)]

    monkeypatch.setattr(service, "get_total_return", tr)
    monkeypatch.setattr(service, "get_bars", bars)


def test_portfolio_api(client, fake_prices):
    from tests.test_portfolio_api import login

    login(client, "bt_user")
    assert len(client.get("/api/backtest/presets").json()["presets"]) >= 6
    body = {"name": "6040", "strategy": {"kind": "fixed", "weights": {"yahoo:SPY": 60, "yahoo:AGG": 40}},
            "start": "2016-01-01", "end": "2020-12-31", "rebalance": "annual", "benchmark": "yahoo:SPY", "monthly": 500000}
    r = client.post("/api/backtest/portfolio", json=body)
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["start"] >= "2016-01-01" and out["benchmark"]["name"].startswith("미국 S&P500")
    assert out["metrics"]["cagr"] < out["benchmark"]["metrics"]["cagr"]  # 채권이 섞여 덜 오름
    assert out["contributed"] > 10_000_000 and out["page"]["title"] == "백테스트: 6040"
    assert any("환율" in n for n in out["notes"])  # 원화 기준 환산 안내
    assert [c["title"] for c in out["page"]["charts"]] == ["성장 (시작 1)", "낙폭 (%)", "연도별 수익률"]
    # 기록 저장
    r = client.post("/api/backtest/portfolio", json={**body, "save": True}).json()
    assert client.get(f"/api/records/poneglyph/{r['record_id']}").json()["title"] == "백테스트: 6040"


def test_portfolio_api_validation(client, fake_prices):
    from tests.test_portfolio_api import login

    login(client, "bt_user2")
    bad = {"strategy": {"kind": "fixed", "weights": {"SPY": 1}}, "start": "2016-01-01"}
    assert client.post("/api/backtest/portfolio", json=bad).status_code == 422  # provider 없음
    late = {"strategy": {"kind": "dual_momentum", "risk": ["yahoo:SPY", "yahoo:EFA"], "safe": "yahoo:AGG"},
            "start": "2015-01-01", "end": "2020-12-31"}
    out = client.post("/api/backtest/portfolio", json=late).json()
    assert out["start"] >= "2016-01-01"  # 12개월 관찰 기간 뒤에 시작
    assert any("늦게 시작" in n for n in out["notes"])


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


def test_whatif_api(client, fake_prices):
    from tests.test_portfolio_api import login

    login(client, "wi_user")
    r = client.post("/api/backtest/whatif", json={"keys": ["yahoo:SPY", "krx:069500", "yahoo:AGG"], "buy_date": "2017-01-02",
                                                   "amount": 1_000_000})
    assert r.status_code == 200, r.text
    out = r.json()
    names = [x["name"] for x in out["rows"]]
    assert names[0].startswith("미국 S&P500") and len(names) == 3  # 수익률 높은 순
    spy = out["rows"][0]
    assert spy["fx_effect"] is not None and spy["local_return"] is not None
    assert (1 + spy["return"]) == pytest.approx((1 + spy["local_return"]) * (1 + spy["fx_effect"]))
    kodex = next(x for x in out["rows"] if x["key"] == "krx:069500")
    assert kodex["fx_effect"] is None
    assert out["total_in"] == 3_000_000 and out["page"]["title"] == "그때 샀다면"
    assert client.post("/api/backtest/whatif", json={"keys": ["yahoo:SPY"], "buy_date": "2999-01-01"}).status_code == 422


def test_watch_groups(client):
    from tests.test_portfolio_api import login

    login(client, "wg_user")
    groups = {g["id"] for g in client.get("/api/watchlist/groups").json()}
    assert {"us_tech", "kr_large", "new_listings", "multi_asset"} <= groups
    assert client.post("/api/watchlist/groups/new_listings").json() == {"added": 2}
    assert client.post("/api/watchlist/groups/new_listings").json() == {"added": 0}  # 중복 없음
    assert sorted(w["asset"]["symbol"] for w in client.get("/api/watchlist").json()) == ["ANT", "SPCX"]  # 2026 상장 종목은 티커로
