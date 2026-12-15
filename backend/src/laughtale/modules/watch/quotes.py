"""관심 종목 시세 → 한 장. 오늘, 1개월, 올해, 1년 등락과 52주 고점 대비."""

from datetime import date, timedelta

from sqlalchemy.orm import Session

from laughtale.core.types import Bar
from laughtale.data.base import DataProviderError
from laughtale.data.prices import get_bars
from laughtale.poneglyph import Chart, Figure, Page, Source, Table
from laughtale.poneglyph.spec import Column


def _chg(bars: list[Bar], back_days: int | None = None, since: date | None = None) -> float | None:
    last = bars[-1]
    if since is not None:
        prev = [b for b in bars if b.date < since]
    else:
        cut = last.date - timedelta(days=back_days or 0)
        prev = [b for b in bars if b.date <= cut]
    if not prev or not prev[-1].close:
        return None
    return (last.close / prev[-1].close - 1) * 100


def quote_rows(db: Session, items: list[tuple[str, str, str, str]], today: date | None = None) -> list[dict]:
    """items: (provider, symbol, name, currency)."""
    today = today or date.today()
    rows = []
    for provider, symbol, name, ccy in items:
        if provider == "manual":
            rows.append({"name": name, "symbol": symbol, "note": "비상장, 시세 없음"})
            continue
        try:
            bars = get_bars(db, provider, symbol, today - timedelta(days=400), today)
        except (DataProviderError, KeyError, ValueError) as e:
            rows.append({"name": name, "symbol": symbol, "note": f"조회 실패: {e}"})
            continue
        if len(bars) < 2:
            rows.append({"name": name, "symbol": symbol, "note": "시세 없음"})
            continue
        hi = max(b.close for b in bars[-252:])  # 종가 기준 (장중 고가는 출처에 따라 튀는 값이 있음)
        rows.append({"key": f"{provider}:{symbol}", "name": name, "symbol": symbol, "currency": ccy, "price": bars[-1].close, "date": bars[-1].date.isoformat(),
                     "d1": (bars[-1].close / bars[-2].close - 1) * 100 if bars[-2].close else None,
                     "m1": _chg(bars, 30), "ytd": _chg(bars, since=date(bars[-1].date.year, 1, 1)), "y1": _chg(bars, 365),
                     "from_high": (bars[-1].close / hi - 1) * 100 if hi else None, "note": ""})
    return rows


def build(rows: list[dict], today: date | None = None) -> Page:
    priced = [r for r in rows if r.get("price") is not None]
    if not rows:
        return Page(title="관심 종목", asof=today or date.today(), lead="관심 종목 없음.",
                    empty="시세 화면에서 종목을 고르고 '관심 종목 추가', 또는 아래 추천 묶음 추가")
    ups = [r for r in priced if (r["d1"] or 0) > 0]
    figures = [Figure(key="n", label="종목 수", value=len(priced), format="number"),
               Figure(key="up", label="오늘 상승", value=len(ups), format="number", tone="up")]
    lead = "{n}개 중 오늘 {up}개 상승."
    ytd = [r for r in priced if r["ytd"] is not None]
    if ytd:
        best, worst = max(ytd, key=lambda r: r["ytd"]), min(ytd, key=lambda r: r["ytd"])
        figures += [Figure(key="best", label="올해 최고", value=best["ytd"], format="signed_pct", tone="up" if best["ytd"] > 0 else "down"),
                    Figure(key="worst", label="올해 최저", value=worst["ytd"], format="signed_pct", tone="up" if worst["ytd"] > 0 else "down")]
        lead += f" 올해 가장 많이 오른 종목 {best['name']} ({{best}}), 가장 약한 종목 {worst['name']} ({{worst}})."
    for r in priced:
        r["price_txt"] = (f"${r['price']:,.2f}" if r["currency"] == "USD" else f"{r['price']:,.0f}원" if r["currency"] == "KRW"
                          else f"{r['price']:,.2f} {r['currency']}")
    table = Table(
        title="관심 종목 시세", note="종가 기준 (장중이면 최근 값), 등락은 현지 통화",
        columns=[Column(key="name", label="종목"), Column(key="price_txt", label="현재가", format="text"),
                 Column(key="d1", label="오늘", format="signed_pct", tone_by_sign=True),
                 Column(key="m1", label="1개월", format="signed_pct", tone_by_sign=True),
                 Column(key="ytd", label="올해", format="signed_pct", tone_by_sign=True, bar=True),
                 Column(key="y1", label="1년", format="signed_pct", tone_by_sign=True),
                 Column(key="from_high", label="52주 고점 대비", format="signed_pct", tone_by_sign=True),
                 Column(key="note", label="비고")],
        rows=sorted(priced, key=lambda r: -(r["ytd"] or -1e9)) + [r for r in rows if r.get("price") is None],
    )
    charts = [Chart(kind="hbar", title="올해 등락", format="signed_pct",
                    data=[{"label": r["name"], "value": round(r["ytd"], 1)} for r in sorted(ytd, key=lambda r: -r["ytd"])])] if ytd else []
    near_high = [r["name"] for r in priced if r["from_high"] is not None and r["from_high"] > -3]
    deep = [r["name"] for r in priced if r["from_high"] is not None and r["from_high"] < -30]
    insights = []
    if near_high:
        insights.append("52주 고점 근처 (3% 이내): " + ", ".join(near_high))
    if deep:
        insights.append("52주 고점보다 30% 넘게 아래: " + ", ".join(deep))
    return Page(title="관심 종목", asof=today or date.today(), lead=lead, figures=figures, table=table, charts=charts,
                insights=insights, sources=[Source(name="시세", method="Yahoo, KRX, Upbit 일별 종가")])
