"""시세 정제. Yahoo 환율(USDKRW=X 등)은 하루만 튀었다가 바로 돌아오는 잘못된 값이 섞여 있음."""

import pandas as pd


def remove_spikes(s: pd.Series, jump: float = 0.02, agree: float = 0.01) -> tuple[pd.Series, int]:
    """하루짜리 튐 제거: 전날과 다음날은 서로 비슷한데(agree 이내) 그날만 둘 다와 jump 이상 다르면
    양옆 평균으로 바꿈. 추세로 움직인 날(다음날도 그 수준 유지)은 그대로 둠. 반환: (정제 시계열, 바꾼 개수)."""
    fixed = 0
    vals = s.astype(float).to_numpy(copy=True)
    for i in range(1, len(vals) - 1):
        a, x, b = vals[i - 1], vals[i], vals[i + 1]
        if a <= 0 or b <= 0:
            continue
        if abs(a / b - 1) <= agree and abs(x / a - 1) >= jump and abs(x / b - 1) >= jump:
            vals[i] = (a + b) / 2
            fixed += 1
    return pd.Series(vals, index=s.index), fixed
