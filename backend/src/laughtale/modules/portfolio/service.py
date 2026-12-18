"""보유 현황 계산: 거래 원장을 누적해 (계좌, 종목)별 수량, 평균단가, 원화 취득원가를 구한다.

순수 계산만. 시세와 환율은 호출 측이 넣는다 (modules/portfolio/valuation.py).
"""

from collections import defaultdict
from dataclasses import dataclass

from laughtale.core.returns import split_fx
from laughtale.db.models import Transaction

EPS = 1e-12


@dataclass
class Position:
    account_id: int
    asset_id: int
    quantity: float = 0.0
    cost: float = 0.0  # 자산 통화 기준 취득원가 (이동평균법)
    cost_krw: float = 0.0  # 거래일 환율로 환산한 원화 취득원가
    realized_krw: float = 0.0  # 실현손익 (원화)
    dividends_krw: float = 0.0  # 세후 배당, 이자 (원화)
    manual_price: float | None = None  # 시세 없는 자산의 마지막 평가가
    last_fx: float = 1.0  # 마지막 거래 환율 (현재 환율을 못 받을 때 대신 사용)

    @property
    def avg_price(self) -> float:
        return self.cost / self.quantity if self.quantity > EPS else 0.0


def build_positions(txs: list[Transaction]) -> dict[tuple[int, int], Position]:
    """(account_id, asset_id) → Position. 모두 판 종목도 실현손익 때문에 남겨 둔다."""
    pos: dict[tuple[int, int], Position] = {}
    for t in sorted(txs, key=lambda t: (t.trade_date, t.id or 0)):
        key = (t.account_id, t.asset_id)
        p = pos.get(key) or pos.setdefault(key, Position(t.account_id, t.asset_id))
        fee, tax = t.fee or 0.0, t.tax or 0.0
        fx = t.fx_rate or 1.0
        if t.kind in ("buy", "sell"):
            p.last_fx = fx
        if t.kind == "buy":
            p.quantity += t.quantity
            p.cost += t.quantity * t.price + fee
            p.cost_krw += (t.quantity * t.price + fee) * fx
            p.manual_price = t.price
        elif t.kind == "sell":
            if t.quantity > p.quantity + EPS:
                raise ValueError(f"보유 수량보다 많이 매도: 계좌 {t.account_id}, 종목 {t.asset_id}, {t.trade_date}")
            ratio = t.quantity / p.quantity if p.quantity > EPS else 0.0
            sold_cost, sold_cost_krw = p.cost * ratio, p.cost_krw * ratio
            p.realized_krw += (t.quantity * t.price - fee - tax) * fx - sold_cost_krw
            p.cost -= sold_cost
            p.cost_krw -= sold_cost_krw
            p.quantity -= t.quantity
            p.manual_price = t.price
        elif t.kind in ("dividend", "interest"):
            p.dividends_krw += ((t.amount or 0.0) - tax) * fx
        elif t.kind == "price":
            p.manual_price = t.price
        else:
            raise ValueError(f"알 수 없는 거래 종류: {t.kind}")
    return pos


@dataclass
class Holding:
    account_id: int
    asset_id: int
    quantity: float
    avg_price: float
    last_price: float  # 자산 통화
    fx_now: float
    value_krw: float
    cost_krw: float
    pnl_krw: float
    return_pct: float
    realized_krw: float
    dividends_krw: float
    price_effect_krw: float = 0.0  # 원화 평가손익 중 가격이 움직여 생긴 몫
    fx_effect_krw: float = 0.0  # 환율이 움직여 생긴 몫 (원화 자산은 0)


def value_positions(positions: dict[tuple[int, int], Position], last_prices: dict[int, float],
                    fx_now: dict[int, float]) -> list[Holding]:
    """last_prices, fx_now: asset_id → 최신가(자산 통화), 현재 환율. 시세가 없으면 마지막 거래가."""
    out = []
    for (acc, aid), p in positions.items():
        last = last_prices.get(aid) or p.manual_price or p.avg_price
        fx = fx_now.get(aid) or p.last_fx
        value = p.quantity * last * fx if p.quantity > EPS else 0.0
        price_fx, fx_fx = split_fx(p.quantity, p.cost, p.cost_krw, last, fx) if p.quantity > EPS else (0.0, 0.0)
        out.append(Holding(
            account_id=acc, asset_id=aid, quantity=p.quantity if p.quantity > EPS else 0.0,
            avg_price=p.avg_price, last_price=last, fx_now=fx, value_krw=value, cost_krw=p.cost_krw,
            pnl_krw=value - p.cost_krw,
            return_pct=(value / p.cost_krw - 1) * 100 if p.cost_krw > EPS else 0.0,
            realized_krw=p.realized_krw, dividends_krw=p.dividends_krw, price_effect_krw=price_fx, fx_effect_krw=fx_fx,
        ))
    return out


def group_weights(holdings: list[Holding], key) -> list[tuple[str, float, float]]:
    """key(holding) → 그룹 이름. [(그룹, 원화 평가액, 비중%)] 큰 순."""
    total = sum(h.value_krw for h in holdings)
    acc: dict[str, float] = defaultdict(float)
    for h in holdings:
        if h.value_krw > 0:
            acc[key(h)] += h.value_krw
    return sorted(((g, v, v / total * 100 if total else 0.0) for g, v in acc.items()),
                  key=lambda x: -x[1])
