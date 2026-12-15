"""워크포워드 검증: step 거래일마다 다시 학습하고 다음 step 일을 예측.

미래 정보 차단:
- 피처는 그날까지의 가격으로만 (features.py)
- 표본 s 의 라벨은 s+h 일 종가가 있어야 확정 → i 일에 학습할 때는 s+h <= i 인 표본만 (purge)
- i 일에 학습한 모델로 i ~ i+step-1 일을 예측 (그날 종가 이후 판단, 체결은 백테스트에서 다음 날)
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from laughtale.modules.forecast import models


@dataclass
class WalkForwardConfig:
    horizon: int = 21  # 예측 기간 (거래일)
    step: int = 63  # 재학습 간격 (거래일)
    min_train: int = 756  # 최소 학습 표본 (약 3년)
    train_window: int | None = None  # None 이면 처음부터 전부 (확장), 숫자면 최근 N 거래일만
    model: str = "logistic"


def walk_forward(X: pd.DataFrame, fwd: pd.Series, cfg: WalkForwardConfig) -> pd.DataFrame:
    """반환: 날짜별 prob(상승 확률), fwd(실제 h일 수익률, 모르면 NaN), up, fold(학습 시점)."""
    X = X.dropna()
    fwd = fwd.reindex(X.index)
    y = (fwd > 0).astype(float).where(fwd.notna())
    n, h = len(X), cfg.horizon
    first = cfg.min_train + h
    if n <= first:
        raise ValueError(f"데이터 부족: 피처가 있는 거래일 {n}일, 최소 {first}일 필요")
    out = []
    for i in range(first, n, cfg.step):
        lo = 0 if cfg.train_window is None else max(0, i - h - cfg.train_window)
        tx, ty = X.iloc[lo: i - h + 1], y.iloc[lo: i - h + 1]
        ok = ty.notna()
        tx, ty = tx[ok], ty[ok]
        if ty.nunique() < 2:
            continue
        m = models.make(cfg.model)
        m.fit(tx.to_numpy(), ty.to_numpy())
        px = X.iloc[i: i + cfg.step]
        prob = m.predict_proba(px.to_numpy())[:, 1]
        out.append(pd.DataFrame({"prob": prob, "fold": X.index[i]}, index=px.index))
    res = pd.concat(out)
    res["fwd"] = fwd.reindex(res.index)
    res["up"] = y.reindex(res.index)
    return res


def fit_latest(X: pd.DataFrame, fwd: pd.Series, cfg: WalkForwardConfig) -> tuple[float, pd.Timestamp]:
    """라벨이 확정된 전체로 학습 → 마지막 날 기준 다음 h일 상승 확률."""
    X = X.dropna()
    y = (fwd.reindex(X.index) > 0).astype(float).where(fwd.reindex(X.index).notna())
    ok = y.notna()
    if cfg.train_window:
        ok &= np.arange(len(X)) >= len(X) - cfg.horizon - cfg.train_window
    m = models.make(cfg.model)
    m.fit(X[ok].to_numpy(), y[ok].to_numpy())
    return float(m.predict_proba(X.iloc[[-1]].to_numpy())[0, 1]), X.index[-1]
