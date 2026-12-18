from datetime import date

import pytest

from laughtale.db.models import Transaction
from laughtale.modules.portfolio.service import build_positions
from laughtale.modules.tax.engine import overseas_capital_gains_tax, pension_tax_credit
from laughtale.modules.valuation.dcf import dcf


def test_portfolio_avg_cost_krw():
    from laughtale.modules.portfolio.service import value_positions

    T = lambda i, d, k, q, p, fx=1300.0, **kw: Transaction(
        id=i, account_id=1, asset_id=1, trade_date=date(2026, d, 1), kind=k, quantity=q, price=p, fx_rate=fx, **kw)
    txs = [T(1, 1, "buy", 10, 100), T(2, 2, "buy", 10, 200, fx=1400.0), T(3, 3, "sell", 5, 300, fx=1350.0)]
    pos = build_positions(txs)[(1, 1)]
    assert pos.quantity == 15 and pos.avg_price == pytest.approx(150)
    # 원화 원가: 10*100*1300 + 10*200*1400 = 4,100,000 → 5/20 매도 후 3,075,000
    assert pos.cost_krw == pytest.approx(3_075_000)
    assert pos.realized_krw == pytest.approx(5 * 300 * 1350 - 1_025_000)
    h = value_positions({(1, 1): pos}, {1: 200}, {1: 1500})[0]
    assert h.value_krw == pytest.approx(15 * 200 * 1500)
    assert h.return_pct == pytest.approx((4_500_000 / 3_075_000 - 1) * 100)


def test_oversell_rejected():
    txs = [Transaction(id=1, account_id=1, asset_id=1, trade_date=date(2026, 1, 1), kind="buy", quantity=1, price=10),
           Transaction(id=2, account_id=1, asset_id=1, trade_date=date(2026, 1, 2), kind="sell", quantity=2, price=10)]
    with pytest.raises(ValueError):
        build_positions(txs)


def test_fx_fallback_uses_last_trade_fx():
    from laughtale.modules.portfolio.service import value_positions

    txs = [Transaction(id=1, account_id=1, asset_id=1, trade_date=date(2026, 1, 1), kind="buy", quantity=1, price=10, fx_rate=1400)]
    h = value_positions(build_positions(txs), {1: 12}, {})[0]
    assert h.value_krw == pytest.approx(12 * 1400)


def test_pension_credit_caps():
    r = pension_tax_credit(pension_savings=8_000_000, irp=5_000_000, gross_salary=50_000_000, year=2026)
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


def test_allocation_looks_through_etf():
    from laughtale.db.models import Asset
    from laughtale.modules.portfolio.allocation import allocation_class, allocation_label

    A = lambda sym, name, cls: Asset(provider="x", symbol=sym, name=name, asset_class=cls, currency="KRW")
    assert allocation_class(A("TLT", "iShares 20+ Year Treasury Bond ETF", "etf")) == "bond"
    assert allocation_class(A("411060", "ACE KRX금현물", "etf")) == "gold"
    assert allocation_class(A("069500", "KODEX 200", "etf")) == "equity"
    assert allocation_class(A("KRW-BTC", "비트코인", "crypto")) == "crypto"
    assert allocation_label(A("TLT", "미 장기채", "etf")) == "채권 (ETF)"


def test_price_cache_does_not_commit_caller_session(monkeypatch):
    """시세 캐시 저장이 호출 측의 미확정 변경(CSV 미리보기 등)을 같이 커밋하면 안 됨."""
    from laughtale.core.types import Bar
    from laughtale.data import prices
    from laughtale.db.base import SessionLocal, init_db
    from laughtale.db.models import Account, User

    class Fake:
        def daily_bars(self, symbol, start, end):
            return [Bar(date=start, open=1, high=1, low=1, close=1, volume=0)]

    monkeypatch.setattr(prices, "get_provider", lambda name: Fake())
    init_db()
    with SessionLocal() as db:
        u = User(username="cache_iso", password_hash="x")
        db.add(u)
        db.flush()
        db.add(Account(user_id=u.id, name="미확정", broker="manual", account_type="general"))
        assert prices.get_bars(db, "fake", "ZZZ", date(2026, 1, 2), date(2026, 1, 2))
        db.rollback()
    with SessionLocal() as db:
        assert db.query(User).filter_by(username="cache_iso").first() is None


def test_price_cache_extends_old_window(monkeypatch):
    """과거 구간을 받은 직후 더 뒤 과거 구간을 물어도 이어 받음 (최근 5분 규칙은 캐시 끝이 오늘 근처일 때만)."""
    from datetime import timedelta

    from laughtale.core.types import Bar
    from laughtale.data import prices
    from laughtale.db.base import SessionLocal, init_db

    class Fake:
        def daily_bars(self, symbol, start, end):
            out, d = [], start
            while d <= end:
                out.append(Bar(date=d, open=1, high=1, low=1, close=1))
                d += timedelta(days=1)
            return out

    monkeypatch.setattr(prices, "get_provider", lambda name: Fake())
    init_db()
    with SessionLocal() as db:
        assert len(prices.get_bars(db, "fake", "OLD", date(2008, 1, 1), date(2008, 1, 10))) == 10
        assert len(prices.get_bars(db, "fake", "OLD", date(2008, 1, 5), date(2008, 1, 20))) == 16  # 이어서 1월 20일까지
        later = prices.get_bars(db, "fake", "OLD", date(2008, 1, 21), date(2008, 2, 1))
        assert later and later[-1].date == date(2008, 2, 1)
