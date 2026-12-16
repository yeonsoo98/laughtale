"""'매달 모았다면': 매달 첫 거래일에 같은 금액을 샀을 때의 결과.

팔지 않고, 매달 정한 비율에서 모자란 자산을 더 사서 비율을 맞춤 (그대로 두면 많이 오른 자산 몫만 커짐).

계산만 (네트워크, DB 없음). prices 는 원화로 환산한 일별 가격 표.
"""

import pandas as pd


def yearly_rate(flows: list[float], final: float) -> float | None:
    """매달 초 flows 를 넣어 마지막에 final 이 됐을 때의 연 수익률 (넣은 시점을 반영, 이분법)."""
    n = len(flows)
    if n < 12 or final <= 0:
        return None

    def grown(m: float) -> float:
        return sum(f * (1 + m) ** (n - i) for i, f in enumerate(flows))

    lo, hi = -0.5, 0.5
    for _ in range(80):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if grown(mid) < final else (lo, mid)
    return (1 + lo) ** 12 - 1


def simulate(prices: pd.DataFrame, weights: dict[str, float], monthly: float, start: pd.Timestamp) -> dict:
    keys = [k for k, w in weights.items() if w > 0]
    total = sum(weights[k] for k in keys)
    if not keys or total <= 0:
        raise ValueError("비율이 모두 0")
    p = prices[keys].sort_index().ffill()
    starts = [p[k].first_valid_index() for k in keys]
    if any(s is None for s in starts):
        raise ValueError("가격 자료 없음")
    first = max(starts)
    p = p[p.index >= max(pd.Timestamp(start), first)]
    if len(p) < 2:
        raise ValueError("기간이 짧아 계산 불가")
    buys = p.groupby([p.index.year, p.index.month]).head(1)  # 달마다 첫 거래일
    target = pd.Series({k: weights[k] / total for k in keys})
    held, spent, orders = pd.Series(0.0, index=keys), pd.Series(0.0, index=keys), []
    for _, px in buys.iterrows():
        have = held * px
        short = (target * (have.sum() + monthly) - have).clip(lower=0)
        pay = short / short.sum() * monthly
        held, spent = held + pay / px, spent + pay
        orders.append(pay / px)
    units = pd.DataFrame(orders, index=buys.index).reindex(p.index).fillna(0).cumsum()
    values = units * p
    value = values.sum(axis=1)
    paid = pd.Series(float(monthly), index=buys.index).reindex(p.index).fillna(0).cumsum()
    ratio = value / paid - 1
    # 가장 힘들었던 때: 새로 넣은 돈의 영향을 뺀 지수가 고점에서 가장 많이 내려간 날
    grow = ((units.shift() * p).sum(axis=1) / value.shift()).iloc[1:]
    index = pd.concat([pd.Series([1.0], index=p.index[:1]), grow.cumprod()])
    fall = index / index.cummax() - 1
    worst = fall.idxmin()
    weekly = p.index.to_series().resample("W-FRI").last().dropna()
    days = sorted({*weekly, p.index[0], p.index[-1]})
    return {
        "from": p.index[0].date().isoformat(), "to": p.index[-1].date().isoformat(),
        "late": bool(first > pd.Timestamp(start) + pd.Timedelta(days=10)),
        "months": len(buys), "paid": float(paid.iloc[-1]), "value": float(value.iloc[-1]),
        "ret": float(ratio.iloc[-1]), "yearly": yearly_rate([monthly] * len(buys), float(value.iloc[-1])),
        "worst": float(fall[worst]), "worst_on": worst.date().isoformat(),
        "assets": [{"key": k, "weight": float(target[k]), "paid": float(spent[k]),
                    "value": float(values[k].iloc[-1])} for k in keys],
        "series": [{"date": d.date().isoformat(), "paid": round(float(paid[d])), "value": round(float(value[d]))} for d in days],
    }
