"""오늘의 거시경제 카드 만들기와 저장 (하루 한 장). 데이터는 data 계층에서만 받음."""

import logging
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from laughtale.core.config import get_settings
from laughtale.data.base import DataProviderError
from laughtale.data.fx import fx_label, fx_source
from laughtale.data.news import headlines
from laughtale.data.prices import get_bars
from laughtale.data.registry import get_provider
from laughtale.db.models import MacroCard
from laughtale.modules.macro.comment import MODEL, comment
from laughtale.modules.macro.daily import BY_KEY, build, indicator

log = logging.getLogger(__name__)


def _series(db: Session, provider: str, symbol: str, start: date) -> list[tuple[date, float]]:
    try:
        return [(b.date, b.close) for b in get_bars(db, provider, symbol, start)]
    except (DataProviderError, KeyError) as e:
        log.warning("오늘의 거시경제 %s %s: %s", provider, symbol, e)
        return []


def collect(db: Session, today: date) -> list[dict]:
    start = today - timedelta(days=21)
    s = get_settings()
    src = {"usdkrw": fx_source("USD"), "ust2y": ("fedboard", "UST2Y"), "ust10y": ("fedboard", "UST10Y"),
           "ndx": ("yahoo", "^NDX"), "kospi": ("yahoo", "^KS11"), "gold": ("yahoo", "GC=F")}
    if get_provider("ecos").is_available():
        src["ktb10y"] = ("ecos", "817Y002/010210000")
    if s.personal_sources:
        src["btc"] = ("upbit", "KRW-BTC")
    data = {k: _series(db, *v, start) for k, v in src.items()}
    long, short = dict(data["ust10y"]), dict(data["ust2y"])
    data["spread"] = [(d, long[d] - short[d]) for d in sorted(long) if d in short]
    out = []
    for key in BY_KEY:
        if key in data and (ind := indicator(BY_KEY[key], data[key], fx_label("USD") if key == "usdkrw" else None)):
            out.append(ind)
    return out


def make_card(db: Session, today: date, refresh: bool = False) -> MacroCard:
    card = db.scalar(select(MacroCard).where(MacroCard.day == today))
    if card and not refresh:
        return card
    data = build(collect(db, today), headlines(), today)
    text = comment(data, get_settings().anthropic_api_key)
    if card is None:
        card = MacroCard(day=today, data=data)
        db.add(card)
    card.data, card.comment, card.comment_model = data, text, MODEL if text else None
    card.updated_at = datetime.now(UTC)
    db.commit()
    return card
