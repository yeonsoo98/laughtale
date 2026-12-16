"""지금 가격이 적당한지 쉽게 확인: 지금 PER 을 그 회사의 과거 범위와 비교.

범위 = 과거 10년 PER 의 하위 20% ~ 상위 20% 값 x 최근 1년 이익. 이익이 없거나 자료가 짧으면 판단하지 않고 이유를 알려줌.
"""

MIN_MONTHS = 24


def judge(price: float, eps_now: float | None, eps_next: float | None, band: dict) -> dict:
    if eps_now is None:
        return {"verdict": None, "why": "회사 이익 자료가 없는 종목. ETF, 코인, 금은 이익으로 가격을 따질 수 없음"}
    if eps_now <= 0:
        return {"verdict": None, "why": "최근 1년 동안 손실을 낸 회사라 이익으로 가격을 따질 수 없음"}
    per, n = price / eps_now, band.get("n", 0)
    out = {"per": per, "eps": eps_now, "months": n}
    if n < MIN_MONTHS:
        return {**out, "verdict": None, "why": "비교할 과거 자료가 2년보다 짧아 판단 보류"}
    low, mid, high = band["low"], band["mid"], band["high"]
    verdict = "low" if per < low else "high" if per > high else "fair"
    return {**out, "verdict": verdict, "why": "", "per_low": low, "per_mid": mid, "per_high": high,
            "low": low * eps_now, "mid": mid * eps_now, "high": high * eps_now,
            # 내년 이익이 예상대로 나오고 평소 배수를 받을 때
            "next": mid * eps_next if eps_next and eps_next > 0 else None, "eps_next": eps_next}
