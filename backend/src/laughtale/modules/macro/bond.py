"""채권 가격과 금리. 순수 계산.

- price: 표면금리(쿠폰), 만기 수익률, 남은 기간으로 채권 값 (액면 100 기준)
- durations: 맥컬리 듀레이션(현금 받는 평균 시점, 년)과 수정 듀레이션(금리 1%p 변화에 가격이 몇 % 움직이나)
- approx_change: 금리가 dy 만큼 변할 때 가격 변화 어림 = -수정듀레이션 x dy + 0.5 x 볼록성 x dy^2
"""


def _flows(coupon: float, years: float, freq: int) -> list[tuple[float, float]]:
    n = max(1, round(years * freq))
    c = 100 * coupon / freq
    return [((i + 1) / freq, c + (100 if i == n - 1 else 0)) for i in range(n)]


def price(coupon: float, ytm: float, years: float, freq: int = 2) -> float:
    """coupon, ytm: 연 비율 (0.03 = 3%). freq: 1년에 이자 받는 횟수 (국고채 2회)."""
    if years <= 0:
        raise ValueError("남은 기간은 0보다 커야 함")
    return sum(cf / (1 + ytm / freq) ** (t * freq) for t, cf in _flows(coupon, years, freq))


def durations(coupon: float, ytm: float, years: float, freq: int = 2) -> dict:
    p = price(coupon, ytm, years, freq)
    flows = _flows(coupon, years, freq)
    pv = [(t, cf / (1 + ytm / freq) ** (t * freq)) for t, cf in flows]
    mac = sum(t * v for t, v in pv) / p
    mod = mac / (1 + ytm / freq)
    conv = sum(v * t * (t + 1 / freq) for t, v in pv) / (p * (1 + ytm / freq) ** 2)
    return {"price": p, "macaulay": mac, "modified": mod, "convexity": conv}


def approx_change(modified: float, dy: float, convexity: float = 0.0) -> float:
    """dy: 금리 변화 (0.01 = 1%p). 반환: 가격 변화율 (-0.05 = -5%)."""
    return -modified * dy + 0.5 * convexity * dy * dy


def holding_return(ytm: float, modified: float, dy: float, years: float = 1.0, convexity: float = 0.0) -> float:
    """1년 들고 있을 때 대략의 수익률: 이자(만기 수익률) + 금리 변화로 인한 가격 변화. 채권 ETF 설명용 어림."""
    return ytm * years + approx_change(modified, dy, convexity)
