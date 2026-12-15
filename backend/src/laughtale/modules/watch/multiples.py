"""멀티플(배수) 고르는 근거: 과거 범위, 같은 업종 비교, 성장 반영(PEG), 시나리오, EV/EBITDA.

계산만 (네트워크, DB 없음). 화면은 이 결과로 그림을 그리고, 배수를 바꾸면 적정주가를 바로 다시 계산.

PER 방식: 적정주가 = 배수 x EPS
EV/EBITDA 방식: 적정 EV = 배수 x EBITDA → 적정 시가총액 = 적정 EV - 순차입금 (부채 - 현금) → 적정주가 = 적정 시가총액 / 주식 수
"""

from bisect import bisect_right
from datetime import date
from statistics import median

MIN_TTM_USD = 0.4  # 과거 EPS 는 소수 둘째 자리 반올림 → 4분기 합이 이보다 작으면 오차가 5% 넘어 PER 이 튐


def quantile(xs: list[float], q: float) -> float:
    s = sorted(xs)
    if len(s) == 1:
        return s[0]
    pos = (len(s) - 1) * q
    lo = int(pos)
    hi = min(lo + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (pos - lo)


def _stats(vals: list[float]) -> dict:
    if not vals:
        return {}
    return {"low": quantile(vals, 0.2), "mid": median(vals), "high": quantile(vals, 0.8), "min": min(vals), "max": max(vals)}


def monthly(closes: list[tuple[date, float]]) -> list[tuple[date, float]]:
    """월말 종가 (마지막 달은 최근 값)."""
    out: dict[tuple[int, int], tuple[date, float]] = {}
    for d, c in closes:
        out[(d.year, d.month)] = (d, c)
    return [out[k] for k in sorted(out)]


def per_band(eps: list[tuple[str, float]], closes: list[tuple[date, float]], currency: str, years: int = 10) -> dict:
    """분기 EPS 발표 이력 + 종가 → 월별 PER (그 시점 최근 4분기 합 기준) 과 범위.

    하단 = 하위 20%, 중앙 = 중앙값, 상단 = 상위 20% (극단값 몇 개에 끌려가지 않게).
    """
    ttm: list[tuple[date, float]] = []
    for i in range(3, len(eps)):
        ttm.append((date.fromisoformat(eps[i][0]), sum(v for _, v in eps[i - 3:i + 1])))
    if not ttm or not closes:
        return {"points": [], "n": 0, "skipped": 0}
    dates = [d for d, _ in ttm]
    cut = closes[-1][0].replace(year=closes[-1][0].year - years)
    points, skipped = [], 0
    for d, c in monthly([x for x in closes if x[0] >= max(cut, dates[0])]):
        i = bisect_right(dates, d) - 1
        if i < 0:
            continue
        e = ttm[i][1]
        if e <= 0 or (currency != "KRW" and e < MIN_TTM_USD):
            skipped += 1
            continue
        per = c / e
        if per > 400:
            skipped += 1
            continue
        points.append((d.isoformat(), round(per, 2)))
    vals = [p for _, p in points]
    return {"points": points, "n": len(points), "skipped": skipped, "from": points[0][0] if points else None, **_stats(vals)}


def ev_now(data: dict, price: float | None) -> dict:
    """지금 EV, EBITDA (최근 4분기 합), EV/EBITDA."""
    out: dict = {"issue": ""}
    fc, pc = data.get("financial_currency"), data.get("currency")
    if fc and pc and fc.upper() != pc.upper():
        out["issue"] = f"재무제표 통화({fc})와 주가 통화({pc})가 달라 EV 계산 안 함 (해외 상장 주식, ADR)"
        return out
    shares = data.get("shares")
    cap = price * shares if price and shares else data.get("market_cap")
    debt = (data.get("debt") or [None, None])[1]
    cash = (data.get("cash") or [None, None])[1]
    q = data.get("ebitda_q") or []
    out.update(market_cap=cap, debt=debt, cash=cash, shares=shares, ebitda_q=q, debt_at=(data.get("debt") or [None])[0])
    if cap is None or shares is None:
        out["issue"] = "주식 수나 시가총액 자료 없음"
        return out
    debt, cash = debt or 0.0, cash or 0.0
    out["net_debt"] = debt - cash
    out["ev"] = cap + debt - cash
    if len(q) < 4:
        out["issue"] = "분기 EBITDA 가 4개 미만 (은행, 보험처럼 EBITDA 를 쓰지 않는 업종이거나 자료 없음)"
        return out
    ebitda = sum(v for _, v in q)
    out["ebitda"] = ebitda
    if ebitda <= 0:
        out["issue"] = "최근 4분기 EBITDA 합이 0 이하 → EV/EBITDA 계산 안 함"
        return out
    out["multiple"] = out["ev"] / ebitda
    return out


def ev_fair(multiple: float, ebitda: float, net_debt: float, shares: float) -> float | None:
    if not shares:
        return None
    return (multiple * ebitda - net_debt) / shares


def ev_band(hist: dict, closes: list[tuple[date, float]]) -> dict:
    """연간 결산일마다 EV/EBITDA (그날 종가 x 주식 수 + 부채 - 현금) / 그해 EBITDA. 보통 4~5개."""
    debt = dict(hist.get("debt_a") or [])
    cash = dict(hist.get("cash_a") or [])
    shares = dict(hist.get("shares_a") or [])
    cd = [d for d, _ in closes]
    points = []
    for end, e in sorted(hist.get("ebitda_a") or []):
        if e is None or e <= 0 or end not in shares:
            continue
        i = bisect_right(cd, date.fromisoformat(end)) - 1
        if i < 0:
            continue
        ev = closes[i][1] * shares[end] + (debt.get(end) or 0) - (cash.get(end) or 0)
        points.append((end, round(ev / e, 2)))
    return {"points": points, "n": len(points), **_stats([v for _, v in points])}


def peg(per: float | None, growth: float | None) -> dict:
    """PEG = PER / (EPS 성장률 x 100). 1 이면 성장률만큼의 PER 을 받는 셈 (피터 린치 기준)."""
    out: dict = {"growth": growth, "peg": None, "per_at_1": None, "issue": ""}
    if growth is None:
        out["issue"] = "성장률 예상 없음"
        return out
    if growth <= 0:
        out["issue"] = "내년 EPS 가 줄어든다는 예상 → PEG 의미 없음"
        return out
    out["per_at_1"] = growth * 100
    if per:
        out["peg"] = per / (growth * 100)
    if growth > 0.5:
        out["issue"] = "성장률이 매우 높음 (적자 탈출, 경기 회복 반등일 수 있음) → PEG 기준 PER 이 과하게 나올 수 있음"
    return out


def scenarios(band: dict, current: float | None, saved: dict | None) -> dict:
    """비관, 기준, 낙관 배수. 저장한 값 > 과거 범위 (하단, 중앙, 상단) > 지금 배수 x 0.8, 1, 1.2."""
    if saved and all(saved.get(k) for k in ("bear", "base", "bull")):
        return {**{k: saved[k] for k in ("bear", "base", "bull")}, "from": "saved"}
    if band.get("n", 0) >= 3:
        return {"bear": round(band["low"], 1), "base": round(band["mid"], 1), "bull": round(band["high"], 1), "from": "band"}
    if current:
        return {"bear": round(current * 0.8, 1), "base": round(current, 1), "bull": round(current * 1.2, 1), "from": "current"}
    return {"bear": None, "base": None, "bull": None, "from": "none"}


def peer_stats(peers: list[dict], key: str, field: str) -> dict:
    vals = [p[field] for p in peers if p.get(field) is not None and p[field] > 0]
    others = [p[field] for p in peers if p.get(field) is not None and p[field] > 0 and p["key"] != key]
    return {"median": median(vals) if vals else None, "median_others": median(others) if others else None, "n": len(vals)}
