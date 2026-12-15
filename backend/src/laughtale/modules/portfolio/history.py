"""평가액 추이와 기간 수익률. 스냅샷을 쌓지 않고 거래 원장 + 과거 시세, 환율로 다시 계산.

- 날짜 축은 달력일 (코인은 주말에도 움직임). 주식 휴장일은 직전 종가 유지
- 시세가 아직 없는 날, 수동 자산은 거래 단가(평가가 갱신 포함)로 평가
- 수익률은 시간가중(TWR): 그날 들어오고 나간 돈(매수, 매도, 배당)을 빼고 전일 평가액 대비
"""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta

import pandas as pd

from laughtale.db.models import Transaction

PERIODS = {"1개월": 30, "3개월": 91, "1년": 365}


@dataclass
class History:
    frame: pd.DataFrame  # index: 날짜, columns: value, invested, flow, index
    returns: dict[str, float | None]  # 기간 → 수익률(%), 기간보다 기록이 짧으면 None


def _series(points: dict[date, float], idx: pd.DatetimeIndex) -> pd.Series:
    if not points:
        return pd.Series(float("nan"), index=idx)
    s = pd.Series(points, dtype=float)
    s.index = pd.to_datetime(s.index)
    return s.sort_index().reindex(idx.union(s.index)).ffill().reindex(idx)


def portfolio_history(txs: list[Transaction], currency_of: dict[int, str],
                      closes: dict[int, dict[date, float]], fx: dict[str, dict[date, float]],
                      end: date | None = None) -> History | None:
    trades = [t for t in txs if t.kind in ("buy", "sell", "dividend", "interest", "price")]
    if not trades:
        return None
    end = end or date.today()
    idx = pd.date_range(min(t.trade_date for t in trades), end, freq="D")
    value = pd.Series(0.0, index=idx)
    flow = pd.Series(0.0, index=idx)

    by_asset: dict[int, list[Transaction]] = defaultdict(list)
    for t in sorted(trades, key=lambda t: (t.trade_date, t.id or 0)):
        by_asset[t.asset_id].append(t)

    for aid, ts in by_asset.items():
        qty_delta: dict[date, float] = defaultdict(float)
        trade_px: dict[date, float] = {}
        trade_fx: dict[date, float] = {}
        for t in ts:
            fxr = t.fx_rate or 1.0
            if t.kind == "buy":
                qty_delta[t.trade_date] += t.quantity
                flow[pd.Timestamp(t.trade_date)] += (t.quantity * t.price + (t.fee or 0)) * fxr
            elif t.kind == "sell":
                qty_delta[t.trade_date] -= t.quantity
                flow[pd.Timestamp(t.trade_date)] -= (t.quantity * t.price - (t.fee or 0) - (t.tax or 0)) * fxr
            elif t.kind in ("dividend", "interest"):
                flow[pd.Timestamp(t.trade_date)] -= ((t.amount or 0) - (t.tax or 0)) * fxr
            if t.kind in ("buy", "sell", "price") and t.price > 0:
                trade_px[t.trade_date] = t.price
            trade_fx[t.trade_date] = fxr
        q = pd.Series(qty_delta, dtype=float)
        q.index = pd.to_datetime(q.index)
        qty = q.reindex(idx, fill_value=0.0).cumsum().clip(lower=0)
        px = _series(closes.get(aid, {}), idx).combine_first(_series(trade_px, idx))
        ccy = currency_of.get(aid, "KRW")
        f = (pd.Series(1.0, index=idx) if ccy == "KRW"
             else _series(fx.get(ccy, {}), idx).combine_first(_series(trade_fx, idx)))
        value = value.add((qty * px * f).fillna(0.0))

    prev = value.shift(1)
    r = ((value - flow) / prev - 1).where(prev > 0, 0.0).fillna(0.0)
    frame = pd.DataFrame({"value": value, "invested": flow.cumsum(), "flow": flow,
                          "index": 100 * (1 + r).cumprod()})
    return History(frame, period_returns(frame["index"], end))


def period_returns(index: pd.Series, end: date) -> dict[str, float | None]:
    first = index.index[0].date()
    out: dict[str, float | None] = {}

    def ret(since: date) -> float | None:
        if since < first:
            return None
        base = index[: pd.Timestamp(since)].iloc[-1]
        return round((index.iloc[-1] / base - 1) * 100, 2)

    for name, days in PERIODS.items():
        out[name] = ret(end - timedelta(days=days))
    out["올해"] = ret(date(end.year, 1, 1) - timedelta(days=1)) if date(end.year, 1, 1) > first else None
    out["전체"] = round((index.iloc[-1] / 100 - 1) * 100, 2)
    return out
