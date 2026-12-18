"""실제 외부 API 호출. `uv run pytest -m network`"""

from datetime import date, timedelta

import pytest

from laughtale.data.registry import get_provider

START = date.today() - timedelta(days=30)

CASES = [
    ("upbit", "KRW-BTC"),          # 코인
    ("yahoo", "SPY"),              # 미국 ETF
    ("yahoo", "GC=F"),             # 금 선물
    ("yahoo", "CL=F"),             # WTI 원유 선물
    ("yahoo", "TLT"),              # 미 장기채 ETF
    ("yahoo", "KRW=X"),            # 원달러 환율
    ("krx", "005930"),             # 삼성전자
    ("krx", "411060"),             # ACE KRX금현물 ETF
    ("fedboard", "UST10Y"),        # 미국 10년물 (연준 H.15)
    ("coinbase", "BTC-USD"),       # 해외 비트코인
]


@pytest.mark.network
@pytest.mark.parametrize("provider,symbol", CASES)
def test_daily_bars(provider, symbol):
    bars = get_provider(provider).daily_bars(symbol, START, date.today())
    assert len(bars) >= 5, f"{provider}:{symbol} {len(bars)} bars"
    assert bars[-1].close > 0


@pytest.mark.network
@pytest.mark.parametrize("provider,q,expect", [
    ("krx", "KODEX 200", "069500"), ("krx", "005930", "005930"),
    ("yahoo", "apple", "AAPL"), ("upbit", "비트코인", "KRW-BTC"),
])
def test_search(provider, q, expect):
    assert expect in [i.symbol for i in get_provider(provider).search(q)]


@pytest.mark.network
def test_fx_to_krw_history():
    from laughtale.db.base import SessionLocal, init_db
    from laughtale.modules.portfolio.valuation import fx_to_krw

    init_db()
    with SessionLocal() as db:
        v = fx_to_krw(db, "USD", date(2026, 6, 1))
    assert 900 < v < 2500
