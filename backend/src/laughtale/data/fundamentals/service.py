"""종목 키(provider:symbol) → 재무. 출처 고르기 + DB 캐시 (LT_FUNDAMENTALS_TTL_DAYS 일)."""

import logging
from datetime import UTC, datetime, timedelta

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from laughtale.core.config import get_settings
from laughtale.data.fundamentals.base import Fundamentals, FundamentalsError
from laughtale.data.fundamentals.dart import DartProvider
from laughtale.data.fundamentals.sec import SecProvider
from laughtale.data.fundamentals.yahoo import YahooFundamentals
from laughtale.db.models import FundamentalSnapshot

log = logging.getLogger(__name__)
SEC, DART, YAHOO = SecProvider(), DartProvider(), YahooFundamentals()


def candidates(key: str) -> list[tuple[object, str]]:
    """시도할 (출처, 그 출처의 심볼) 순서."""
    provider, _, symbol = key.partition(":")
    if provider == "krx":
        out = [(DART, symbol)] if DART.available() else []
        return out + [(YAHOO, f"{symbol}.KS"), (YAHOO, f"{symbol}.KQ")]
    if provider == "yahoo":
        if symbol.endswith((".KS", ".KQ")):
            return ([(DART, symbol[:-3])] if DART.available() else []) + [(YAHOO, symbol)]
        if "." not in symbol and "=" not in symbol and "^" not in symbol:
            return [(SEC, symbol), (YAHOO, symbol)]
        return [(YAHOO, symbol)]
    raise FundamentalsError(f"재무 미지원 자산: {key} (주식만)")


def _load(db: Session, source: str, symbol: str) -> FundamentalSnapshot | None:
    return db.scalar(select(FundamentalSnapshot).where(FundamentalSnapshot.source == source, FundamentalSnapshot.symbol == symbol))


def get_fundamentals(db: Session, key: str, refresh: bool = False) -> Fundamentals:
    ttl = timedelta(days=get_settings().fundamentals_ttl_days)
    errors = []
    for prov, symbol in candidates(key):
        snap = _load(db, prov.name, symbol)
        fresh = snap is not None and datetime.now(UTC) - _aware(snap.fetched_at) < ttl
        if snap is not None and fresh and not refresh:
            return Fundamentals.from_json(snap.data)
        try:
            f = prov.annual(symbol)
        except (FundamentalsError, httpx.HTTPError, ValueError, KeyError) as e:
            errors.append(f"{prov.name}: {e}")
            if snap is not None:  # 갱신 실패 시 예전 값이라도
                old = Fundamentals.from_json(snap.data)
                old.notes.append(f"갱신 실패, {snap.fetched_at:%Y-%m-%d} 저장분 사용")
                return old
            continue
        if snap is None:
            snap = FundamentalSnapshot(source=prov.name, symbol=symbol, data={})
            db.add(snap)
        snap.data, snap.fetched_at = f.to_json(), datetime.now(UTC)
        db.commit()
        return f
    raise FundamentalsError("재무 없음: " + "; ".join(errors))


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)  # SQLite 는 시간대 정보를 버림
