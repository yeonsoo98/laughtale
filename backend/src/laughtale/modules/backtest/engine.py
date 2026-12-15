"""벡터화 백테스트. 전략은 가격 → 목표 비중(0~1) 시계열을 돌려주는 함수."""

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
import pandas as pd

Strategy = Callable[[pd.Series], pd.Series]


def sma_cross(fast: int = 20, slow: int = 60) -> Strategy:
    def run(close: pd.Series) -> pd.Series:
        return (close.rolling(fast).mean() > close.rolling(slow).mean()).astype(float)
    return run


def buy_and_hold() -> Strategy:
    return lambda close: pd.Series(1.0, index=close.index)


@dataclass
class BacktestResult:
    equity: pd.Series
    cagr: float
    mdd: float
    sharpe: float
    trades: int


def run_backtest(close: pd.Series, strategy: Strategy, fee_rate: float = 0.00015,
                 periods_per_year: int = 252) -> BacktestResult:
    close = close.dropna()
    # 신호는 다음 봉에 체결 (미래 참조 방지)
    weight = strategy(close).shift(1).fillna(0.0).clip(0, 1)
    ret = close.pct_change().fillna(0.0)
    turnover = weight.diff().abs().fillna(weight.abs())
    strat_ret = weight * ret - turnover * fee_rate
    equity = (1 + strat_ret).cumprod()

    years = max(len(close) / periods_per_year, 1e-9)
    cagr = equity.iloc[-1] ** (1 / years) - 1 if len(equity) else 0.0
    mdd = float((equity / equity.cummax() - 1).min()) if len(equity) else 0.0
    std = strat_ret.std()
    sharpe = float(strat_ret.mean() / std * np.sqrt(periods_per_year)) if std > 0 else 0.0
    return BacktestResult(equity=equity, cagr=float(cagr), mdd=mdd, sharpe=sharpe,
                          trades=int((turnover > 0).sum()))
