"""시세 조회 진입점. DB 캐시(price_bars)를 먼저 보고 모자란 구간만 provider 에서 받는다.

캐시 저장은 호출 측 세션과 분리된 별도 세션에서 커밋한다. 호출 측이 아직 확정하지 않은 변경
(예: CSV 가져오기 미리보기 중의 거래)을 캐시 커밋이 함께 저장해 버리는 일을 막기 위함.
"""

import logging
import time
from datetime import date, timedelta

from sqlalchemy import delete, func, select, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from laughtale.core.types import Bar
from laughtale.data.registry import get_provider
from laughtale.db.base import SessionLocal
from laughtale.db.models import PriceBar

log = logging.getLogger(__name__)


def _cached(db: Session, provider: str, symbol: str, start: date, end: date) -> list[Bar]:
    rows = db.scalars(
        select(PriceBar)
        .where(PriceBar.provider == provider, PriceBar.symbol == symbol,
               PriceBar.date >= start, PriceBar.date <= end)
        .order_by(PriceBar.date)
    )
    return [Bar(date=r.date, open=r.open, high=r.high, low=r.low, close=r.close, volume=r.volume,
                adj_close=r.adj_close) for r in rows]


def _store(provider: str, symbol: str, bars: list[Bar]) -> bool:
    """받은 구간을 통째로 교체 (장중에 저장된 당일 봉도 최신 값으로 갱신). 별도 세션에서 커밋.

    캐시는 보조 수단: 호출 측이 쓰기 중이라 잠겨 있으면 저장을 건너뛰고 False.
    """
    if not bars:
        return True
    with SessionLocal() as own:
        try:
            if own.bind.dialect.name == "sqlite":
                own.execute(text("PRAGMA busy_timeout=300"))
            own.execute(delete(PriceBar).where(
                PriceBar.provider == provider, PriceBar.symbol == symbol,
                PriceBar.date >= bars[0].date, PriceBar.date <= bars[-1].date,
            ))
            own.add_all(PriceBar(provider=provider, symbol=symbol, **b.model_dump()) for b in bars)
            own.commit()
            return True
        except OperationalError as e:
            own.rollback()
            log.info("시세 캐시 저장 건너뜀 %s %s: %s", provider, symbol, e.orig)
            return False
        finally:
            if own.bind.dialect.name == "sqlite":
                own.execute(text("PRAGMA busy_timeout=5000"))


_recent: dict[tuple[str, str], float] = {}  # 최근 끝부분을 다시 받은 시각 (같은 종목을 몇 분 안에 또 받지 않음)
TAIL_TTL = 300.0
_head: dict[tuple[str, str], tuple[date, float]] = {}  # 이 날짜부터 받아 봤음 (상장 전이라 비어 있는 구간을 매번 다시 받지 않음)
HEAD_TTL = 86400.0


def get_bars(db: Session, provider: str, symbol: str, start: date, end: date | None = None) -> list[Bar]:
    end = end or date.today()
    lo, hi = db.execute(
        select(func.min(PriceBar.date), func.max(PriceBar.date))
        .where(PriceBar.provider == provider, PriceBar.symbol == symbol)
    ).one()
    p = get_provider(provider)
    tried, at = _head.get((provider, symbol), (date.max, -1e9))
    known_empty = tried <= start and time.monotonic() - at < HEAD_TTL
    if lo is None or (lo > start and not known_empty):
        # 예전에 받은 구간까지 이어서 받음 (사이가 비면 나중에 채워지지 않음)
        fetched = p.daily_bars(symbol, start, max(end, lo) if lo else end)
        if fetched:
            _head[(provider, symbol)] = (start, time.monotonic())
    elif hi <= end and hi >= date.today() - timedelta(days=7) and time.monotonic() - _recent.get((provider, symbol), -1e9) < TAIL_TTL:
        fetched = []  # 5분 안에 이미 끝부분(최근)을 받음. 캐시 끝이 과거면 이 규칙 없이 이어 받음
    elif hi < end:
        # 마지막 캐시일부터 다시 받음 (그날이 장중 미완성 봉이었을 수 있음)
        fetched = p.daily_bars(symbol, hi, end)
        _recent[(provider, symbol)] = time.monotonic()
    elif hi == end:
        fetched = p.daily_bars(symbol, end, end)
        _recent[(provider, symbol)] = time.monotonic()
    else:
        fetched = []
    _store(provider, symbol, fetched)
    # 캐시 저장 성공 여부와 무관하게 같은 결과: 캐시 + 방금 받은 봉 (받은 쪽 우선)
    merged = {b.date: b for b in _cached(db, provider, symbol, start, end)}
    merged.update({b.date: b for b in fetched if start <= b.date <= end})
    return [merged[d] for d in sorted(merged)]


TOTAL_RETURN_PROVIDERS = {"yahoo"}  # 배당 재투자 가격(adj_close)을 주는 곳


def get_total_return(db: Session, provider: str, symbol: str, start: date,
                     end: date | None = None) -> tuple[list[tuple[date, float]], bool]:
    """백테스트용 가격. 배당 재투자 반영 가격이 있으면 그것, 없으면 종가.

    반환: ([(날짜, 가격)], 배당 반영 여부). adj_close 가 생기기 전에 캐시된 구간은 한 번 다시 받음.
    """
    end = end or date.today()
    bars = get_bars(db, provider, symbol, start, end)
    if provider in TOTAL_RETURN_PROVIDERS and any(b.adj_close is None for b in bars):
        fresh = get_provider(provider).daily_bars(symbol, start, end)
        _store(provider, symbol, fresh)
        merged = {b.date: b for b in bars}
        merged.update({b.date: b for b in fresh if start <= b.date <= end})
        bars = [merged[d] for d in sorted(merged)]
    adjusted = provider in TOTAL_RETURN_PROVIDERS and bool(bars) and all(b.adj_close is not None for b in bars)
    return [(b.date, b.adj_close if b.adj_close is not None else b.close) for b in bars], adjusted
