"""재무 → 연도별 수익성, 성장, 안정성 표와 현재 배수 (PER, PBR, EV/EBITDA, FCF 수익률)."""

import math
from dataclasses import dataclass
from datetime import date
from statistics import median

from laughtale.data.fundamentals.base import AnnualReport, Fundamentals


def _div(a: float | None, b: float | None) -> float | None:
    if a is None or b is None or b == 0:
        return None
    return a / b


def cagr(first: float | None, last: float | None, years: float) -> float | None:
    if not first or not last or first <= 0 or last <= 0 or years <= 0:
        return None
    return (last / first) ** (1 / years) - 1


def yearly(f: Fundamentals) -> list[dict]:
    rows, prev = [], None
    for y in f.years:
        rows.append({
            "year": str(y.fiscal_year), "revenue": y.revenue,
            "growth": _pct(_div(y.revenue, prev.revenue) - 1 if prev and _div(y.revenue, prev.revenue) else None),
            "op_margin": _pct(_div(y.operating_income, y.revenue)), "net_income": y.net_income,
            "fcf": y.fcf, "fcf_margin": _pct(_div(y.fcf, y.revenue)),
            "roe": _pct(_div(y.net_income, y.equity)), "debt_to_equity": _pct(_div(y.total_debt, y.equity)),
        })
        prev = y
    return rows


def _pct(v: float | None) -> float | None:
    return None if v is None else round(v * 100, 2)


def growth_summary(f: Fundamentals, span: int = 5) -> dict:
    ys = f.years[-(span + 1):]
    if len(ys) < 2:
        return {"revenue_cagr": None, "fcf_cagr": None, "eps_cagr": None, "span": 0}
    n = ys[-1].fiscal_year - ys[0].fiscal_year
    return {"revenue_cagr": cagr(ys[0].revenue, ys[-1].revenue, n), "fcf_cagr": cagr(ys[0].fcf, ys[-1].fcf, n),
            "eps_cagr": cagr(ys[0].eps, ys[-1].eps, n), "span": n}


@dataclass
class Multiples:
    price: float
    market_cap: float
    enterprise_value: float
    per: float | None
    pbr: float | None
    psr: float | None
    ev_ebitda: float | None
    fcf_yield: float | None
    dividend_yield: float | None
    roe: float | None


def multiples(last: AnnualReport, price: float, shares: float) -> Multiples:
    mcap = price * shares
    ev = mcap + (last.total_debt or 0.0) - (last.cash or 0.0)
    ebitda = (last.operating_income or 0.0) + (last.da or 0.0) if last.operating_income is not None else None
    per = _div(mcap, last.net_income)
    return Multiples(
        price=price, market_cap=mcap, enterprise_value=ev,
        per=per if per and per > 0 else None, pbr=_div(mcap, last.equity), psr=_div(mcap, last.revenue),
        ev_ebitda=_div(ev, ebitda) if ebitda and ebitda > 0 else None, fcf_yield=_div(last.fcf, mcap),
        dividend_yield=_div(last.dividends_paid, mcap), roe=_div(last.net_income, last.equity),
    )


def split_adjusted_shares(reported: float | None, end: date, splits: list[tuple[date, float]], shares_now: float) -> float:
    """그해 주식 수를 지금 기준(분할 반영)으로.

    출처는 나중 보고서에서 과거 주식 수를 재작성하는데, 재작성 시점까지의 분할만 반영됨 → 빠진 건 '나중' 분할들.
    후보: 그대로, 마지막 분할 하나 곱, 마지막 두 개 곱, ... 중 지금 주식 수에 가장 가까운 값
    (자사주 매입, 증자로 2.5배 넘게 변하진 않는다고 봄).
    """
    if not reported:
        return shares_now
    after = sorted((d, r) for d, r in splits if d > end)
    cands, factor = [reported], 1.0
    for _, ratio in reversed(after):
        factor *= ratio
        cands.append(reported * factor)
    best = min(cands, key=lambda c: abs(math.log(c / shares_now)))
    return best if 0.4 < best / shares_now < 2.5 else shares_now


def history_band(f: Fundamentals, price_at: dict[date, float], shares_now: float,
                 splits: list[tuple[date, float]] | None = None) -> dict:
    """해마다 결산일 주가로 PER, PBR → 과거 범위.

    price_at: 결산일 → 그날(또는 직전) 종가, 액면분할 조정 가격 (Yahoo, KRX 종가는 조정됨).
    """
    pers, pbrs, rows = [], [], []
    for y in f.years:
        p = price_at.get(y.period_end)
        if p is None:
            continue
        sh = split_adjusted_shares(y.shares, y.period_end, splits or [], shares_now)
        per = _div(p * sh, y.net_income)
        pbr = _div(p * sh, y.equity)
        if per and per > 0:
            pers.append(per)
        if pbr and pbr > 0:
            pbrs.append(pbr)
        rows.append({"year": str(y.fiscal_year), "per": per if per and per > 0 else None, "pbr": pbr})
    def band(xs):
        return {"min": min(xs), "median": median(xs), "max": max(xs), "n": len(xs)} if xs else None
    return {"per": band(pers), "pbr": band(pbrs), "rows": rows}
