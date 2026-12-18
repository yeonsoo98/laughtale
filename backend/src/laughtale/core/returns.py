"""수익을 가격 효과와 환율 효과로 나누기. 순수 계산 (포트폴리오, 배우기 화면이 함께 씀)."""


def split_fx(quantity: float, cost: float, cost_krw: float, last_price: float, fx_now: float) -> tuple[float, float]:
    """원화 평가손익 = 가격 효과 + 환율 효과 (나머지 없이 정확히 나뉨).

    산 때 평균 환율 f0 = cost_krw / cost, 산 값 c = cost, 지금 값(외화) v = quantity x last_price, 지금 환율 f1.
    가격 효과 = (v - c) x f0  : 환율이 그대로였다면 생긴 손익
    환율 효과 = v x (f1 - f0) : 지금 가진 외화 가치가 환율 변화로 늘거나 준 몫
    합 = v x f1 - c x f0 = 원화 평가액 - 원화 원가.
    """
    if cost <= 0 or quantity <= 0:
        return 0.0, 0.0
    f0 = cost_krw / cost
    value = quantity * last_price
    return (value - cost) * f0, value * (fx_now - f0)
