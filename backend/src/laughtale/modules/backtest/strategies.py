"""고정 비중 전략. 예측 검증이 같은 모의 체결 엔진(portfolio.simulate)을 쓰기 위해 남겨 둠."""

from dataclasses import dataclass

import pandas as pd

CASH = "cash"


@dataclass
class Fixed:
    weights: dict[str, float]
    lookback_days: int = 0

    def assets(self) -> list[str]:
        return list(self.weights)

    def __call__(self, hist: pd.DataFrame) -> dict[str, float]:
        return {k: v for k, v in self.weights.items() if v > 0}
