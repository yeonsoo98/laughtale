"""DCF(현금흐름할인) 적정 주가."""

from dataclasses import dataclass


@dataclass
class DcfResult:
    enterprise_value: float
    equity_value: float
    per_share: float
    pv_terminal_share: float  # 기업가치 중 영구가치 비중 (너무 크면 가정에 민감)


def dcf(fcf_base: float, growth: list[float], discount_rate: float, terminal_growth: float,
        net_debt: float, shares: float) -> DcfResult:
    """fcf_base: 최근 연간 FCF, growth: 향후 연도별 성장률 목록."""
    if discount_rate <= terminal_growth:
        raise ValueError("할인율은 영구성장률보다 커야 함")
    pv, fcf = 0.0, fcf_base
    for t, g in enumerate(growth, start=1):
        fcf *= 1 + g
        pv += fcf / (1 + discount_rate) ** t
    n = len(growth)
    terminal = fcf * (1 + terminal_growth) / (discount_rate - terminal_growth)
    pv_terminal = terminal / (1 + discount_rate) ** n
    ev = pv + pv_terminal
    equity = ev - net_debt
    return DcfResult(ev, equity, equity / shares, pv_terminal / ev if ev else 0.0)
