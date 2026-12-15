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
                    "currency": t.fast_info.get("currency"), **_ev_parts(t), **_profile(t)}
        except Exception as e:  # noqa: BLE001  종목 하나 실패해도 표는 계속
            log.info("EPS 조회 실패 %s: %s", ys, e)
    return {"yahoo": None, "market_cap": None, "quarters": [], "estimate": {}}


def _row(df, names: tuple[str, ...]) -> list[tuple[str, float]]:
    """재무표에서 첫 번째로 있는 행 → [(기간 끝, 값)] 최신순, 빈 값 제외."""
    if df is None or df.empty:
        return []
    for n in names:
        if n in df.index:
            return [(str(c)[:10], v) for c, v in ((c, _num(df.loc[n, c])) for c in df.columns) if v is not None]
    return []


DEBT = ("Total Debt",)
CASH = ("Cash Cash Equivalents And Short Term Investments", "Cash And Cash Equivalents")
SHARES = ("Ordinary Shares Number", "Share Issued")
EBITDA = ("Normalized EBITDA", "EBITDA")


def _ev_parts(t) -> dict:
    """EV/EBITDA 재료: 최근 4분기 EBITDA, 최근 분기 부채, 현금, 주식 수."""
    try:
        qi, qb = t.quarterly_income_stmt, t.quarterly_balance_sheet
    except Exception:  # noqa: BLE001
        return {}
    q_ebitda = _row(qi, EBITDA)[:4]
    debt, cash, shares = _row(qb, DEBT)[:1], _row(qb, CASH)[:1], _row(qb, SHARES)[:1]
    return {"ebitda_q": q_ebitda, "debt": debt[0] if debt else None, "cash": cash[0] if cash else None,
            "shares": _num(t.fast_info.get("shares")) or (shares[0][1] if shares else None)}


def _profile(t) -> dict:
    """업종 (같은 업종 비교용), EPS 성장률 예상 (PEG 용)."""
    out: dict = {}
    try:
        info = t.info or {}
        out["sector"], out["industry"] = info.get("sector") or "", info.get("industry") or ""
        out["financial_currency"] = info.get("financialCurrency") or ""
    except Exception as e:  # noqa: BLE001
        log.info("업종 조회 실패: %s", e)
    try:
        g = t.growth_estimates
        if g is not None and not g.empty and "stockTrend" in g.columns:
            out["growth"] = {k: _num(g.loc[k, "stockTrend"]) for k in ("0y", "+1y", "LTG") if k in g.index}
    except Exception as e:  # noqa: BLE001
        log.info("성장률 예상 조회 실패: %s", e)
    return out


HIST_SOURCE = "yahoo_hist"
HIST_TTL = timedelta(days=5)


def fetch_history(provider: str, symbol: str, yahoo: str | None = None) -> dict:
    """과거 범위용: 분기 EPS 발표 이력 (최대 12년, 조정 EPS, 분할 반영), 연간 EBITDA, 부채, 현금, 주식 수."""
    import yfinance as yf

    cands = [yahoo] if yahoo else yahoo_symbol(provider, symbol)
    for ys in cands:
        try:
            t = yf.Ticker(ys)
            ed = t.get_earnings_dates(limit=52)
            eps = []
            if ed is not None and not ed.empty and "Reported EPS" in ed.columns:
                for d, r in ed.dropna(subset=["Reported EPS"]).sort_index().iterrows():
                    eps.append((str(d)[:10], _num(r["Reported EPS"])))
            ai, ab = t.income_stmt, t.balance_sheet
            if not eps and provider == "krx":
                continue
            return {"yahoo": ys, "eps": [e for e in eps if e[1] is not None], "ebitda_a": _row(ai, EBITDA),
                    "debt_a": _row(ab, DEBT), "cash_a": _row(ab, CASH), "shares_a": _row(ab, SHARES)}
        except Exception as e:  # noqa: BLE001
            log.info("과거 EPS 조회 실패 %s: %s", ys, e)
    return {"yahoo": None, "eps": [], "ebitda_a": [], "debt_a": [], "cash_a": [], "shares_a": []}


def cached(db: Session, provider: str, symbol: str, source: str = SOURCE, ttl: timedelta = TTL) -> dict | None:
    s = db.scalar(select(FundamentalSnapshot).where(FundamentalSnapshot.source == source, FundamentalSnapshot.symbol == f"{provider}:{symbol}"))
    if s is None:
        return None
    at = s.fetched_at if s.fetched_at.tzinfo else s.fetched_at.replace(tzinfo=UTC)
    return {**s.data, "_fresh": datetime.now(UTC) - at < ttl, "_at": at.isoformat()}


def store(db: Session, provider: str, symbol: str, data: dict, source: str = SOURCE) -> None:
    key = f"{provider}:{symbol}"
    s = db.scalar(select(FundamentalSnapshot).where(FundamentalSnapshot.source == source, FundamentalSnapshot.symbol == key))
    if s is None:
        s = FundamentalSnapshot(source=source, symbol=key, data=data)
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
