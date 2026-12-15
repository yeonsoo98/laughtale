from datetime import date

import numpy as np
import pandas as pd
import pytest

from laughtale.db.models import Transaction
from laughtale.modules.backtest.engine import buy_and_hold, run_backtest, sma_cross
from laughtale.modules.portfolio.service import build_positions, summarize
from laughtale.modules.tax.engine import overseas_capital_gains_tax, pension_tax_credit
from laughtale.modules.valuation.dcf import dcf


def test_buy_and_hold_matches_price():
    close = pd.Series([100, 110, 121, 133.1], index=pd.date_range("2024-01-01", periods=4))
    r = run_backtest(close, buy_and_hold(), fee_rate=0)
    # 첫날 종가 신호 → 첫날 종가에 진입한 것과 같음 (다음 봉 수익부터 반영)
    assert r.equity.iloc[-1] == pytest.approx(1.331)


def test_sma_no_lookahead():
    rng = np.random.default_rng(0)
    close = pd.Series(100 * np.exp(np.cumsum(rng.normal(0, 0.01, 300))),
                      index=pd.date_range("2023-01-01", periods=300))
    r = run_backtest(close, sma_cross(5, 20))
    assert -1 <= r.mdd <= 0 and r.trades > 0


def test_portfolio_avg_cost():
    txs = [
        Transaction(id=1, asset_id=1, trade_date=date(2026, 1, 1), kind="buy", quantity=10, price=100),
        Transaction(id=2, asset_id=1, trade_date=date(2026, 2, 1), kind="buy", quantity=10, price=200),
        Transaction(id=3, asset_id=1, trade_date=date(2026, 3, 1), kind="sell", quantity=5, price=300),
    ]
    pos = build_positions(txs)[1]
    assert pos.quantity == 15 and pos.avg_price == pytest.approx(150)
    assert pos.realized_pnl == pytest.approx(750)
    s = summarize({1: pos}, {1: 200})
    assert s.total_value == 3000 and s.positions[0].return_pct == pytest.approx(33.333, rel=1e-3)


def test_pension_credit_caps():
    r = pension_tax_credit(pension_savings=8_000_000, irp=5_000_000, gross_salary=50_000_000)
    assert r.eligible_pension_savings == 6_000_000 and r.eligible_total == 9_000_000
    assert r.credit == round(9_000_000 * 0.165)


def test_overseas_tax():
    assert overseas_capital_gains_tax(2_000_000) == 0
    assert overseas_capital_gains_tax(3_500_000) == round(1_000_000 * 0.22)


def test_dcf_sanity():
    r = dcf(100, [0.1] * 5, 0.1, 0.02, net_debt=0, shares=10)
    assert r.per_share > 0 and 0 < r.pv_terminal_share < 1
    with pytest.raises(ValueError):
        dcf(100, [0.1], 0.02, 0.03, 0, 1)


def test_price_cache_refreshes_today(monkeypatch):
    from laughtale.core.types import Bar
    from laughtale.data import prices
    from laughtale.db.base import SessionLocal, init_db

    calls = []

    class Fake:
        close = 100.0

        def daily_bars(self, symbol, start, end):
            calls.append((start, end))
            return [Bar(date=end, open=1, high=1, low=1, close=self.close)]

    fake = Fake()
    monkeypatch.setattr(prices, "get_provider", lambda name: fake)
    init_db()
    d = date(2026, 12, 15)
    with SessionLocal() as db:
        assert prices.get_bars(db, "fake", "X", d, d)[-1].close == 100
        fake.close = 105  # 장중 → 장마감 값 변경
        assert prices.get_bars(db, "fake", "X", d, d)[-1].close == 105
        assert len(prices.get_bars(db, "fake", "X", d, d)) == 1
