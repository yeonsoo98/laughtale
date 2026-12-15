"""시세 조회 진입점. DB 캐시(price_bars)를 먼저 보고 모자란 구간만 provider 에서 받는다."""

from datetime import date

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from laughtale.core.types import Bar
from laughtale.data.registry import get_provider
from laughtale.db.models import PriceBar


def _cached(db: Session, provider: str, symbol: str, start: date, end: date) -> list[Bar]:
    rows = db.scalars(
        select(PriceBar)
        .where(PriceBar.provider == provider, PriceBar.symbol == symbol,
               PriceBar.date >= start, PriceBar.date <= end)
        .order_by(PriceBar.date)
    )
    return [Bar(date=r.date, open=r.open, high=r.high, low=r.low, close=r.close, volume=r.volume)
            for r in rows]


def _store(db: Session, provider: str, symbol: str, bars: list[Bar]) -> None:
    """받은 구간을 통째로 교체 (장중에 저장된 당일 봉도 최신 값으로 갱신)."""
    if not bars:
        return
    db.execute(delete(PriceBar).where(
        PriceBar.provider == provider, PriceBar.symbol == symbol,
        PriceBar.date >= bars[0].date, PriceBar.date <= bars[-1].date,
    ))
    db.add_all(PriceBar(provider=provider, symbol=symbol, **b.model_dump()) for b in bars)
    db.commit()


def get_bars(db: Session, provider: str, symbol: str, start: date, end: date | None = None) -> list[Bar]:
    end = end or date.today()
    lo, hi = db.execute(
        select(func.min(PriceBar.date), func.max(PriceBar.date))
        .where(PriceBar.provider == provider, PriceBar.symbol == symbol)
    ).one()
    p = get_provider(provider)
    if lo is None or lo > start:
        _store(db, provider, symbol, p.daily_bars(symbol, start, end))
    elif hi < end:
        # 마지막 캐시일부터 다시 받음 (그날이 장중 미완성 봉이었을 수 있음)
        _store(db, provider, symbol, p.daily_bars(symbol, hi, end))
    elif hi == end:
        _store(db, provider, symbol, p.daily_bars(symbol, end, end))
    return _cached(db, provider, symbol, start, end)
