"""DCF(현금흐름할인) 적정 주가, 역DCF(현재가에 담긴 성장률), 민감도 표."""

from dataclasses import dataclass


@dataclass
class DcfResult:
    enterprise_value: float
    equity_value: float
    per_share: float
    pv_terminal_share: float  # 기업가치 중 영구가치 비중 (너무 크면 가정에 민감)


def dcf(fcf_base: float, growth: list[float], discount_rate: float, terminal_growth: float,
        net_debt: float, shares: float) -> DcfResult:
    """fcf_base: 기준 연간 FCF, growth: 향후 연도별 성장률 목록."""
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


def growth_path(g_start: float, g_terminal: float, years: int = 10, high_years: int = 5) -> list[float]:
    """2단계: 처음 high_years 년은 g_start, 이후 영구성장률까지 직선으로 낮아짐."""
    fade = years - high_years
    path = [g_start] * min(high_years, years)
    for i in range(1, fade + 1):
        path.append(g_start + (g_terminal - g_start) * i / (fade + 1))
    return path


def implied_growth(target_per_share: float, fcf_base: float, discount_rate: float, terminal_growth: float,
                   net_debt: float, shares: float, years: int = 10, high_years: int = 5) -> float | None:
    """역DCF: 현재가를 정당화하려면 처음 high_years 년 FCF 가 연 몇 % 성장해야 하나 (이분법)."""
    def value(g: float) -> float:
        return dcf(fcf_base, growth_path(g, terminal_growth, years, high_years), discount_rate, terminal_growth,
                   net_debt, shares).per_share

    lo, hi = -0.5, 1.5
    if fcf_base <= 0 or not (value(lo) <= target_per_share <= value(hi)):
        return None
    for _ in range(80):
        mid = (lo + hi) / 2
        if value(mid) < target_per_share:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def sensitivity(fcf_base: float, g_start: float, discount_rates: list[float], terminal_growths: list[float],
                net_debt: float, shares: float, years: int = 10, high_years: int = 5) -> list[dict]:
    """할인율 x 영구성장률 → 주당 가치 표 (heatmap 용 [{row, col, value}])."""
    out = []
    for r in discount_rates:
        for g in terminal_growths:
            v = None
            if r > g:
                v = dcf(fcf_base, growth_path(g_start, g, years, high_years), r, g, net_debt, shares).per_share
            out.append({"row": f"할인율 {r * 100:.1f}%", "col": f"영구 {g * 100:.1f}%", "value": v})
    return out
