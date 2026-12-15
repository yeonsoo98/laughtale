"""보유 현황 계산: 거래 원장을 누적해 수량, 평균단가를 구하고 최신가로 평가한다."""

from collections import defaultdict
from dataclasses import dataclass, field

from laughtale.db.models import Transaction


@dataclass
class Position:
    asset_id: int
    quantity: float = 0.0
    cost: float = 0.0  # 자산 통화 기준 취득원가 합 (이동평균법)
    realized_pnl: float = 0.0
    dividends: float = 0.0

    @property
    def avg_price(self) -> float:
        return self.cost / self.quantity if self.quantity else 0.0


@dataclass
class Valuation:
    asset_id: int
    quantity: float
    avg_price: float
    last_price: float
    market_value: float
    unrealized_pnl: float
    return_pct: float


@dataclass
class PortfolioSummary:
    positions: list[Valuation] = field(default_factory=list)
    total_value: float = 0.0
    total_cost: float = 0.0

    @property
    def weights(self) -> dict[int, float]:
        if not self.total_value:
            return {}
        return {v.asset_id: v.market_value / self.total_value for v in self.positions}


def build_positions(txs: list[Transaction]) -> dict[int, Position]:
    pos: dict[int, Position] = defaultdict(lambda: Position(asset_id=0))
    for t in sorted(txs, key=lambda t: (t.trade_date, t.id or 0)):
        if t.asset_id is None:
            continue
        p = pos[t.asset_id]
        p.asset_id = t.asset_id
        fee, tax = t.fee or 0.0, t.tax or 0.0
        if t.kind == "buy":
            p.quantity += t.quantity
            p.cost += t.quantity * t.price + fee
        elif t.kind == "sell":
            avg = p.avg_price
            p.realized_pnl += t.quantity * (t.price - avg) - fee - tax
            p.cost -= avg * t.quantity
            p.quantity -= t.quantity
        elif t.kind == "dividend":
            p.dividends += (t.amount or 0.0) - tax
    return {k: v for k, v in pos.items() if v.quantity > 1e-12}


def summarize(positions: dict[int, Position], last_prices: dict[int, float]) -> PortfolioSummary:
    """last_prices: asset_id → 기준통화 환산 최신가. 환산은 호출 측(api) 책임."""
    s = PortfolioSummary()
    for aid, p in positions.items():
        last = last_prices.get(aid, p.avg_price)
        mv = last * p.quantity
        s.positions.append(Valuation(
            asset_id=aid, quantity=p.quantity, avg_price=p.avg_price, last_price=last,
            market_value=mv, unrealized_pnl=mv - p.cost,
            return_pct=(mv / p.cost - 1) * 100 if p.cost else 0.0,
        ))
        s.total_value += mv
        s.total_cost += p.cost
    return s
