"""자산배분 전략. 전략은 '그날까지의 가격 표(hist)' → 목표 비중 {종목: 비중} 을 돌려주는 객체.

엔진이 hist 를 체결일 전날까지만 잘라서 넘기므로 전략이 미래를 볼 수 없음 (구조로 보장).
비중 합이 1 보다 작으면 나머지는 현금(수익 0). SAFE_CASH = "cash".
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd

CASH = "cash"
MONTH_DAYS = 31


def _ret(hist: pd.DataFrame, key: str, months: int) -> float:
    s = hist[key].dropna()
    past = s[: s.index[-1] - pd.DateOffset(months=months)]
    if past.empty:
        return float("nan")
    return float(s.iloc[-1] / past.iloc[-1] - 1)


def _put(w: dict[str, float], key: str, x: float) -> None:
    if key != CASH and x > 0:
        w[key] = w.get(key, 0.0) + x


@dataclass
class Fixed:
    """고정 비중 (올웨더, 60/40 등). 리밸런싱 때마다 이 비중으로 되돌림."""

    weights: dict[str, float]
    lookback_days: int = 0

    def assets(self) -> list[str]:
        return list(self.weights)

    def __call__(self, hist: pd.DataFrame) -> dict[str, float]:
        return {k: v for k, v in self.weights.items() if v > 0}


@dataclass
class TrendFilter:
    """고정 비중 + 추세 필터: 가격이 이동평균 아래인 자산은 그 몫을 안전 자산(또는 현금)으로."""

    weights: dict[str, float]
    sma_days: int = 200
    safe: str = CASH

    @property
    def lookback_days(self) -> int:
        return int(self.sma_days * 1.6)  # 거래일 → 달력일 여유

    def assets(self) -> list[str]:
        return list(self.weights) + ([self.safe] if self.safe != CASH else [])

    def __call__(self, hist: pd.DataFrame) -> dict[str, float]:
        out: dict[str, float] = {}
        for k, w in self.weights.items():
            s = hist[k].dropna()
            ok = len(s) >= self.sma_days and s.iloc[-1] >= s.iloc[-self.sma_days:].mean()
            _put(out, k if ok else self.safe, w)
        return out


@dataclass
class DualMomentum:
    """듀얼 모멘텀 (Antonacci GEM 방식): 위험 자산 중 수익률 1위를 고르고(상대),
    그 수익률이 0 이하면(절대) 안전 자산으로."""

    risk: list[str]
    safe: str
    lookback_months: int = 12

    @property
    def lookback_days(self) -> int:
        return self.lookback_months * MONTH_DAYS + 10

    def assets(self) -> list[str]:
        return list(self.risk) + ([self.safe] if self.safe != CASH else [])

    def __call__(self, hist: pd.DataFrame) -> dict[str, float]:
        rets = {k: _ret(hist, k, self.lookback_months) for k in self.risk}
        best = max(rets, key=lambda k: -np.inf if np.isnan(rets[k]) else rets[k])
        out: dict[str, float] = {}
        _put(out, best if rets[best] > 0 else self.safe, 1.0)
        return out


@dataclass
class Momentum:
    """상대 모멘텀 상위 N개 균등 비중. 절대 모멘텀 필터: 수익률이 0 이하인 종목 몫은 안전 자산으로."""

    universe: list[str]
    top_n: int = 3
    lookback_months: int = 6
    safe: str = CASH
    absolute: bool = True

    @property
    def lookback_days(self) -> int:
        return self.lookback_months * MONTH_DAYS + 10

    def assets(self) -> list[str]:
        return list(self.universe) + ([self.safe] if self.safe != CASH and self.safe not in self.universe else [])

    def __call__(self, hist: pd.DataFrame) -> dict[str, float]:
        rets = {k: _ret(hist, k, self.lookback_months) for k in self.universe}
        ranked = sorted((k for k in rets if not np.isnan(rets[k])), key=lambda k: -rets[k])[: self.top_n]
        out: dict[str, float] = {}
        each = 1.0 / self.top_n
        for k in ranked:
            _put(out, k if (rets[k] > 0 or not self.absolute) else self.safe, each)
        missing = self.top_n - len(ranked)
        if missing > 0:
            _put(out, self.safe, each * missing)
        return out


@dataclass
class InverseVol:
    """변동성 역가중: 최근 변동성이 낮은 자산에 더 많이 (위험을 고르게 나누는 단순한 방법)."""

    universe: list[str]
    window: int = 60  # 거래일

    @property
    def lookback_days(self) -> int:
        return int(self.window * 1.6)

    def assets(self) -> list[str]:
        return list(self.universe)

    def __call__(self, hist: pd.DataFrame) -> dict[str, float]:
        inv = {}
        for k in self.universe:
            v = hist[k].dropna().pct_change().dropna().iloc[-self.window:].std()
            if v and v > 0:
                inv[k] = 1 / v
        tot = sum(inv.values())
        return {k: x / tot for k, x in inv.items()} if tot else {}


def from_spec(spec: dict):
    """API 의 JSON 명세 → 전략 객체."""
    kind = spec.get("kind")
    if kind == "fixed":
        return Fixed(weights=_norm(spec["weights"]))
    if kind == "trend":
        return TrendFilter(weights=_norm(spec["weights"]), sma_days=int(spec.get("sma_days", 200)),
                           safe=spec.get("safe", CASH))
    if kind == "dual_momentum":
        return DualMomentum(risk=list(spec["risk"]), safe=spec.get("safe", CASH),
                            lookback_months=int(spec.get("lookback_months", 12)))
    if kind == "momentum":
        return Momentum(universe=list(spec["universe"]), top_n=int(spec.get("top_n", 3)),
                        lookback_months=int(spec.get("lookback_months", 6)), safe=spec.get("safe", CASH),
                        absolute=bool(spec.get("absolute", True)))
    if kind == "inverse_vol":
        return InverseVol(universe=list(spec["universe"]), window=int(spec.get("window", 60)))
    raise ValueError(f"알 수 없는 전략: {kind}")


def _norm(weights: dict[str, float]) -> dict[str, float]:
    """비중 합이 1 을 넘으면 1 로 맞춤 (100 단위 입력도 허용)."""
    w = {k: float(v) for k, v in weights.items() if float(v) > 0}
    tot = sum(w.values())
    if tot <= 0:
        raise ValueError("비중이 모두 0")
    if tot > 1.0001:
        w = {k: v / tot for k, v in w.items()}
    return w
