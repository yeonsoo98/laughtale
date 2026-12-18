"""레버리지 ETF 의 매일 복리. 순수 계산.

레버리지 ETF 는 '하루' 수익률의 L 배를 목표로 함. 그래서 여러 날이 지나면 기초지수 수익률의 L 배가 아님.
v_t = v_{t-1} x (1 + L x r_t - 비용_t), 비용_t = 보수/252 + (L-1) x 단기금리_t/252 (빌린 돈의 이자)
"""

import math
from pathlib import Path

import yaml

DAYS = 252
RULES_FILE = Path(__file__).with_name("leverage_rules.yaml")


def simulate(returns: list[float], lev: float, fee: float = 0.0, rates: list[float] | None = None) -> list[float]:
    """returns: 기초지수 하루 수익률. rates: 그날 단기금리 (연, 0.05 = 5%). 반환: 1 에서 시작한 가치 (returns 와 같은 길이)."""
    v, out = 1.0, []
    for i, r in enumerate(returns):
        cost = fee / DAYS + (lev - 1) * (rates[i] if rates else 0.0) / DAYS
        v = max(0.0, v * (1 + lev * r - cost))  # 하루에 -100% 아래로는 못 감 (그날 끝)
        out.append(v)
    return out


def naive(total_return: float, lev: float) -> float:
    """사람들이 흔히 기대하는 값: 기간 수익률 x L."""
    return total_return * lev


def zigzag(days: int, move: float, lev: float) -> dict:
    """하루 +move, 다음 날 -move 를 반복. 지수는 제자리 근처인데 레버리지는 줄어드는 '변동성 끌림'."""
    rs = [move if i % 2 == 0 else -move for i in range(days)]
    base = math.prod(1 + r for r in rs)
    levd = math.prod(1 + lev * r for r in rs)
    return {"index": base - 1, "leveraged": levd - 1, "naive": naive(base - 1, lev)}


def drawdown(values: list[float]) -> float:
    peak, worst = 0.0, 0.0
    for v in values:
        peak = max(peak, v)
        if peak > 0:
            worst = min(worst, v / peak - 1)
    return worst


def load_rules() -> dict:
    return yaml.safe_load(RULES_FILE.read_text(encoding="utf-8"))
