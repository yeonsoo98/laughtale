"""사용자 포트폴리오를 DB 에서 읽어 시세, 환율로 평가 (data 계층 사용)."""

import logging
from dataclasses import dataclass
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from laughtale.data.base import DataProviderError
from laughtale.data.fx import fx_source
from laughtale.data.prices import get_bars
from laughtale.db.models import Account, Asset, Transaction
from laughtale.modules.portfolio.history import History, portfolio_history
from laughtale.modules.portfolio.service import Holding, build_positions, value_positions

log = logging.getLogger(__name__)
MANUAL = "manual"  # 시세 없는 자산 (예금, 장외채권, 펀드, 부동산 등)


def fx_to_krw(db: Session, currency: str, on: date | None = None) -> float | None:
    """원 / 통화 1단위. KRW 는 1. 원/달러는 매매기준율 (data/fx.py)."""
    if currency == "KRW":
        return 1.0
    end = on or date.today()
    try:
        bars = get_bars(db, *fx_source(currency), end - timedelta(days=10), end)
    except DataProviderError:
        log.warning("환율 조회 실패 %s", currency)
        return None
    return bars[-1].close if bars else None


def last_price(db: Session, asset: Asset) -> float | None:
    if asset.provider == MANUAL:
        return None
    end = date.today()
    try:
        bars = get_bars(db, asset.provider, asset.symbol, end - timedelta(days=14), end)
    except (DataProviderError, KeyError):
        log.warning("시세 조회 실패 %s %s", asset.provider, asset.symbol)
        return None
    return bars[-1].close if bars else None


@dataclass
class PortfolioView:
    holdings: list[Holding]
    accounts: dict[int, Account]
    assets: dict[int, Asset]
    missing_prices: list[str]  # 시세를 못 받아 마지막 거래가로 평가한 종목


def load_portfolio(db: Session, user_id: int) -> PortfolioView:
    accounts = {a.id: a for a in db.scalars(select(Account).where(Account.user_id == user_id))}
    txs = list(db.scalars(select(Transaction).where(Transaction.account_id.in_(accounts or [0]))))
    positions = build_positions(txs)
    asset_ids = {aid for _, aid in positions}
    assets = {a.id: a for a in db.scalars(select(Asset).where(Asset.id.in_(asset_ids or [0])))}
    held = {aid for (_, aid), p in positions.items() if p.quantity > 1e-12}
    prices, fx, missing = {}, {}, []
    fx_cache: dict[str, float | None] = {}
    for aid in held:
        a = assets[aid]
        lp = last_price(db, a)
        if lp is None and a.provider != MANUAL:
            missing.append(a.name or a.symbol)
        if lp is not None:
            prices[aid] = lp
        if a.currency not in fx_cache:
            fx_cache[a.currency] = fx_to_krw(db, a.currency)
        if fx_cache[a.currency] is None:
            missing.append(f"{a.currency} 환율 (마지막 거래 환율로 대신 평가)")
        else:
            fx[aid] = fx_cache[a.currency]
    return PortfolioView(value_positions(positions, prices, fx), accounts, assets, sorted(set(missing)))


def _closes(db: Session, provider: str, symbol: str, start: date) -> dict[date, float]:
    try:
        return {b.date: b.close for b in get_bars(db, provider, symbol, start)}
    except (DataProviderError, KeyError):
        log.warning("과거 시세 조회 실패 %s %s", provider, symbol)
        return {}


def load_history(db: Session, user_id: int) -> History | None:
    accounts = list(db.scalars(select(Account.id).where(Account.user_id == user_id)))
    txs = list(db.scalars(select(Transaction).where(Transaction.account_id.in_(accounts or [0]))))
    if not txs:
        return None
    start = min(t.trade_date for t in txs) - timedelta(days=10)  # 첫 거래일 직전 종가까지
    assets = {a.id: a for a in db.scalars(select(Asset).where(Asset.id.in_({t.asset_id for t in txs})))}
    closes = {aid: _closes(db, a.provider, a.symbol, start) for aid, a in assets.items() if a.provider != MANUAL}
    fx = {c: _closes(db, *fx_source(c), start) for c in {a.currency for a in assets.values()} - {"KRW"}}
    return portfolio_history(txs, {aid: a.currency for aid, a in assets.items()}, closes, fx)
