"""가격 → 피처 표. 모든 값은 그날 종가까지의 정보로만 계산 (shift 없이 과거 창만 사용)."""

import numpy as np
import pandas as pd

LABELS = {
    "ret_1m": "1개월 수익률", "ret_3m": "3개월 수익률", "ret_6m": "6개월 수익률", "ret_12m": "12개월 수익률",
    "ret_12m_ex1m": "12개월 수익률 (최근 1개월 제외)", "vol_1m": "1개월 변동성", "vol_3m": "3개월 변동성",
    "vol_ratio": "변동성 비율 (1개월/3개월)", "sma50_gap": "50일선 대비", "sma200_gap": "200일선 대비",
    "dd_52w": "52주 고점 대비", "rsi_14": "RSI 14일", "volume_z": "거래량 (60일 평균 대비)",
    "mkt_ret_3m": "시장 3개월 수익률", "mkt_sma200_gap": "시장 200일선 대비",
}
WARMUP = 260  # 12개월 수익률, 52주 고점에 필요한 거래일


def _rsi(close: pd.Series, n: int = 14) -> pd.Series:
    d = close.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    down = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + up / down.replace(0, np.nan))


def make_features(close: pd.Series, volume: pd.Series | None = None, market: pd.Series | None = None) -> pd.DataFrame:
    close = close.astype(float)
    r = close.pct_change()
    f = pd.DataFrame(index=close.index)
    for name, n in (("ret_1m", 21), ("ret_3m", 63), ("ret_6m", 126), ("ret_12m", 252)):
        f[name] = close / close.shift(n) - 1
    f["ret_12m_ex1m"] = close.shift(21) / close.shift(252) - 1
    f["vol_1m"] = r.rolling(21).std() * np.sqrt(252)
    f["vol_3m"] = r.rolling(63).std() * np.sqrt(252)
    f["vol_ratio"] = f["vol_1m"] / f["vol_3m"]
    f["sma50_gap"] = close / close.rolling(50).mean() - 1
    f["sma200_gap"] = close / close.rolling(200).mean() - 1
    f["dd_52w"] = close / close.rolling(252).max() - 1
    f["rsi_14"] = _rsi(close)
    if volume is not None and (volume > 0).sum() > 100:
        v = np.log(volume.reindex(close.index).replace(0, np.nan)).ffill()
        f["volume_z"] = (v - v.rolling(60).mean()) / v.rolling(60).std()
    if market is not None:
        m = market.reindex(close.index).ffill()
        f["mkt_ret_3m"] = m / m.shift(63) - 1
        f["mkt_sma200_gap"] = m / m.rolling(200).mean() - 1
    return f


def make_target(close: pd.Series, horizon: int) -> pd.Series:
    """h 거래일 뒤 수익률 (마지막 h 일은 아직 모름 → NaN)."""
    return close.shift(-horizon) / close - 1
