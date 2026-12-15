"""예측 평가. 겹치는 라벨(매일 표본, h일 수익률) 때문에 유효 표본 수는 대략 N/h 로 보고 검정."""

import math

import pandas as pd
from scipy.stats import binomtest, spearmanr
from sklearn.metrics import roc_auc_score


def score(prob: pd.Series, up: pd.Series, fwd: pd.Series, horizon: int, threshold: float = 0.5) -> dict:
    d = pd.DataFrame({"prob": prob, "up": up, "fwd": fwd}).dropna()
    if d.empty:
        return {"n": 0}
    pred = d["prob"] > threshold
    hit = float((pred == (d["up"] > 0.5)).mean())
    base = float(d["up"].mean())  # 항상 상승이라고 했을 때 적중률
    base_hit = max(base, 1 - base)  # 다수 쪽을 찍는 기준선
    n_eff = max(1, len(d) // horizon)
    k = round(hit * n_eff)
    p = binomtest(k, n_eff, base_hit, alternative="greater").pvalue if n_eff > 1 else 1.0
    auc = float(roc_auc_score(d["up"], d["prob"])) if d["up"].nunique() == 2 else None
    ic = spearmanr(d["prob"], d["fwd"]).statistic if d["prob"].nunique() > 1 else None
    return {"n": len(d), "n_eff": n_eff, "hit": hit, "base_rate": base, "base_hit": base_hit, "edge": hit - base_hit,
            "p_value": float(p), "auc": auc, "ic": None if ic is None or math.isnan(ic) else float(ic),
            "long_share": float(pred.mean())}


def rolling_hit(prob: pd.Series, up: pd.Series, window: int = 252, threshold: float = 0.5) -> pd.DataFrame:
    d = pd.DataFrame({"prob": prob, "up": up}).dropna()
    hit = ((d["prob"] > threshold) == (d["up"] > 0.5)).astype(float).rolling(window).mean()
    base = d["up"].rolling(window).mean()
    return pd.DataFrame({"hit": hit, "base": base.where(base >= 0.5, 1 - base)}).dropna()


def feature_ic(X: pd.DataFrame, fwd: pd.Series) -> dict[str, float]:
    """피처 하나씩과 이후 수익률의 순위 상관 (모델과 무관한 단순 관계)."""
    out = {}
    for c in X.columns:
        d = pd.DataFrame({"x": X[c], "y": fwd}).dropna()
        if len(d) > 50 and d["x"].nunique() > 1:
            out[c] = float(spearmanr(d["x"], d["y"]).statistic)
    return out
