"""성과 지표. 입력은 시간가중 지수(입출금 효과 제외, 시작 1) 의 일별 시계열.

변동성, 샤프, 소르티노는 주간 수익률로 계산 (일별 데이터의 잡음, 휴장일 차이, 코인 주말 거래에 덜 흔들림).
최대 낙폭은 일별로.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass
class Metrics:
    start: str
    end: str
    years: float
    total_return: float      # 전체 수익률
    cagr: float              # 연복리
    vol: float               # 연 변동성
    sharpe: float            # 무위험 수익률 0 가정
    sortino: float
    mdd: float               # 최대 낙폭 (음수)
    mdd_peak: str
    mdd_trough: str
    mdd_recovery: str | None  # 회복 못했으면 None
    longest_underwater_days: int
    calmar: float
    best_year: float | None
    worst_year: float | None
    yearly: dict[str, float]  # 연도 → 수익률 (첫해, 마지막 해는 부분 연도)


def compute(index: pd.Series) -> Metrics:
    index = index.dropna()
    days = (index.index[-1] - index.index[0]).days
    years = max(days / 365.25, 1e-9)
    weekly = index.resample("W-FRI").last().dropna()
    r = weekly.pct_change().dropna()
    if len(r) < 8:  # 너무 짧으면 일별로
        r = index.pct_change().dropna()
    per_year = len(r) / years if years > 0 else 52
    total = float(index.iloc[-1] / index.iloc[0] - 1)
    cagr = float((index.iloc[-1] / index.iloc[0]) ** (1 / years) - 1) if years >= 1 / 365 else 0.0
    std = r.std()
    vol = float(std * np.sqrt(per_year)) if len(r) > 1 else 0.0
    sharpe = float(r.mean() / std * np.sqrt(per_year)) if std and std > 0 else 0.0
    down = r[r < 0].std()
    sortino = float(r.mean() / down * np.sqrt(per_year)) if down and down > 0 else 0.0

    dd = index / index.cummax() - 1
    trough = dd.idxmin()
    peak = index.loc[:trough].idxmax()
    after = index.loc[trough:]
    rec = after[after >= index.loc[peak]]
    recovery = rec.index[0] if len(rec) else None
    longest, run_start, prev_d = 0, None, None  # 고점에서 회복까지 가장 긴 기간 (달력 일수)
    for d, v in dd.items():
        if v < 0 and run_start is None:
            run_start = prev_d or d  # 직전 고점일부터
        elif v >= 0 and run_start is not None:
            longest = max(longest, (d - run_start).days)
            run_start = None
        prev_d = d
    if run_start is not None:
        longest = max(longest, (dd.index[-1] - run_start).days)

    year_end = index.groupby(index.index.year).last()
    prev = year_end.shift(1)
    prev.iloc[0] = index.iloc[0]
    yearly = {str(y): float(v) for y, v in (year_end / prev - 1).items()}
    mdd = float(dd.min())
    return Metrics(
        start=index.index[0].date().isoformat(), end=index.index[-1].date().isoformat(), years=round(years, 2),
        total_return=total, cagr=cagr, vol=vol, sharpe=sharpe, sortino=sortino, mdd=mdd,
        mdd_peak=peak.date().isoformat(), mdd_trough=trough.date().isoformat(),
        mdd_recovery=recovery.date().isoformat() if recovery is not None else None,
        longest_underwater_days=int(longest), calmar=float(cagr / abs(mdd)) if mdd < 0 else 0.0,
        best_year=max(yearly.values()) if yearly else None, worst_year=min(yearly.values()) if yearly else None,
        yearly=yearly,
    )
