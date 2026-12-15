"""분기 EPS 실적과 애널리스트 예상 (Yahoo Finance > Analysis 화면과 같은 출처).

- earnings_history: 최근 4분기 실제 EPS. Yahoo 가 표시하는 방식 그대로 (대부분 회사 발표 조정 EPS = non-GAAP,
  methodology 가 'gaap' 이면 그 회사는 GAAP 값으로 비교됨)
- earnings_estimate: 이번 분기, 다음 분기, 올해, 내년 예상 EPS 평균과 애널리스트 수
- 국내 종목은 Yahoo 기호 (.KS 코스피, .KQ 코스닥) 로 바꿔 조회
"""

import logging
import math
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from laughtale.db.models import FundamentalSnapshot

log = logging.getLogger(__name__)
SOURCE = "yahoo_eps"
TTL = timedelta(hours=20)


def _num(v) -> float | None:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(f) or math.isinf(f) else f


def yahoo_symbol(provider: str, symbol: str) -> list[str]:
    if provider == "krx":
        return [f"{symbol}.KS", f"{symbol}.KQ"]
    if provider == "yahoo":
        return [symbol]
    return []


def fetch(provider: str, symbol: str) -> dict | None:
    """네트워크 조회 (DB 안 씀, 스레드에서 호출 가능). 실패하거나 EPS 가 없으면 None 대신 빈 값 dict."""
    import yfinance as yf

    for ys in yahoo_symbol(provider, symbol):
        try:
            t = yf.Ticker(ys)
            cap = _num(t.fast_info.get("marketCap"))
            if cap is None and provider == "krx":
                continue  # .KS 에 없으면 .KQ
            hist = t.earnings_history
            quarters = []
            if hist is not None and not hist.empty:
                for q, r in hist.sort_index().iterrows():
                    quarters.append({"quarter": str(q)[:10], "actual": _num(r.get("epsActual")), "estimate": _num(r.get("epsEstimate")),
                                     "surprise": _num(r.get("surprisePercent")), "method": str(r.get("methodology") or "")})
            est = {}
            ee = t.earnings_estimate
            if ee is not None and not ee.empty:
                for period in ("0q", "+1q", "0y", "+1y"):
                    if period in ee.index:
                        est[period] = {"avg": _num(ee.loc[period].get("avg")), "n": _num(ee.loc[period].get("numberOfAnalysts"))}
            return {"yahoo": ys, "market_cap": cap, "quarters": quarters[-4:], "estimate": est,
                    "currency": t.fast_info.get("currency")}
        except Exception as e:  # noqa: BLE001  종목 하나 실패해도 표는 계속
            log.info("EPS 조회 실패 %s: %s", ys, e)
    return {"yahoo": None, "market_cap": None, "quarters": [], "estimate": {}}


def cached(db: Session, provider: str, symbol: str) -> dict | None:
    s = db.scalar(select(FundamentalSnapshot).where(FundamentalSnapshot.source == SOURCE, FundamentalSnapshot.symbol == f"{provider}:{symbol}"))
    if s is None:
        return None
    at = s.fetched_at if s.fetched_at.tzinfo else s.fetched_at.replace(tzinfo=UTC)
    return {**s.data, "_fresh": datetime.now(UTC) - at < TTL, "_at": at.isoformat()}


def store(db: Session, provider: str, symbol: str, data: dict) -> None:
    key = f"{provider}:{symbol}"
    s = db.scalar(select(FundamentalSnapshot).where(FundamentalSnapshot.source == SOURCE, FundamentalSnapshot.symbol == key))
    if s is None:
        s = FundamentalSnapshot(source=SOURCE, symbol=key, data=data)
        db.add(s)
    else:
        s.data, s.fetched_at = data, datetime.now(UTC)


def estimate_eps(data: dict, basis: str = "+1y") -> tuple[float | None, str]:
    """적정주가에 쓰는 예상 EPS: basis 가 +1y 면 내년, 없으면 올해. 0y 면 올해만."""
    order = (("+1y", "내년"), ("0y", "올해")) if basis == "+1y" else (("0y", "올해"),)
    for period, label in order:
        v = (data.get("estimate") or {}).get(period, {}).get("avg")
        if v is not None:
            return v, label
    return None, ""
