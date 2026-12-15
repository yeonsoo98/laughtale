"""가치평가 → Poneglyph 한 장. 결론: 지금 가격이 과거 대비 어떤지, 가정에 따라 적정가가 어디인지."""

from datetime import date

from laughtale.modules.valuation.service import Valuation
from laughtale.poneglyph import Chart, Figure, Page, Source, Table
from laughtale.poneglyph.spec import Column

SOURCE_KO = {"sec": "SEC EDGAR 10-K", "dart": "금감원 OpenDART 사업보고서", "yahoo": "Yahoo Finance 재무"}


def money_formats(ccy: str) -> tuple[str, str]:
    return ("usd", "usd_compact") if ccy == "USD" else ("won", "won_compact")


def build(v: Valuation, today: date | None = None) -> Page:
    unit, big = money_formats(v.currency)
    m, per_band = v.multiples, v.band.get("per")
    figures = [Figure(key="price", label="현재가", value=v.price, format=unit)]
    lead = "현재가 {price}"
    if m["per"]:
        figures.append(Figure(key="per", label="PER", value=m["per"], format="x"))
        lead += ", PER {per}"
        if per_band and per_band["n"] >= 3:
            figures.append(Figure(key="per_med", label="과거 PER 중앙값", value=per_band["median"], format="x"))
            lead += f" (과거 {per_band['n']}년 중앙값 {{per_med}})"
    lead += "."
    if v.dcf:
        figures += [Figure(key="fair", label="DCF 적정가", value=v.dcf["per_share"], format=unit),
                    Figure(key="margin", label="현재가 대비", value=v.dcf["margin"] * 100, format="signed_pct",
                           tone="up" if v.dcf["margin"] > 0 else "down")]
        lead += " DCF 적정가 {fair} (현재가 대비 {margin})"
        if v.implied_growth is not None:
            figures.append(Figure(key="implied", label="현재가에 담긴 성장률", value=v.implied_growth * 100, format="pct"))
            lead += f", 현재가는 향후 {v.assumptions['high_years']}년 FCF 연 {{implied}} 성장을 가정한 수준"
        lead += "."

    rows = [{"year": r["year"], "revenue": r["revenue"], "growth": r["growth"], "op_margin": r["op_margin"],
             "net_income": r["net_income"], "fcf": r["fcf"], "roe": r["roe"], "debt": r["debt_to_equity"]} for r in v.yearly[-10:]]
    table = Table(
        title="연도별 재무", note=f"회계연도 기준, {SOURCE_KO.get(v.source, v.source)}",
        columns=[Column(key="year", label="연도"), Column(key="revenue", label="매출", format=big),
                 Column(key="growth", label="매출 성장", format="signed_pct", tone_by_sign=True),
                 Column(key="op_margin", label="영업이익률", format="pct"), Column(key="net_income", label="순이익", format=big),
                 Column(key="fcf", label="FCF", format=big, tone_by_sign=True), Column(key="roe", label="ROE", format="pct"),
                 Column(key="debt", label="차입금/자본", format="pct")],
        rows=rows,
    )
    charts = []
    if v.sensitivity:
        charts.append(Chart(kind="heatmap", title="적정가 민감도", format=unit, ref=v.price, data=v.sensitivity,
                            note=f"할인율 x 영구성장률, 성장률 {v.assumptions['growth'] * 100:.1f}% 고정. 현재가보다 높으면 빨강"))
    per_rows = [{"label": r["year"], "value": round(r["per"], 1)} for r in v.band["rows"] if r["per"]][-10:]
    if per_rows and m["per"]:
        per_rows.append({"label": "현재", "value": round(m["per"], 1)})
        charts.append(Chart(kind="hbar", title="PER 추이", note="결산일 주가 / 그해 순이익", format="x", data=per_rows))

    a = v.assumptions
    insights = []
    if v.dcf:
        insights.append(f"가정: 할인율 {a['discount_rate'] * 100:.1f}%, 처음 {a['high_years']}년 성장 {a['growth'] * 100:.1f}% 후 "
                        f"{a['years']}년차까지 영구성장 {a['terminal_growth'] * 100:.1f}% 로 낮아짐, 기준 FCF {a['fcf_base_note']}")
    g = v.growth
    if g["span"]:
        parts = [f"{name} {x * 100:+.1f}%" for name, x in (("매출", g["revenue_cagr"]), ("FCF", g["fcf_cagr"]), ("EPS", g["eps_cagr"])) if x is not None]
        if parts:
            insights.append(f"최근 {g['span']}년 연평균 성장: " + ", ".join(parts))
    extra = []
    if m["pbr"]:
        extra.append(f"PBR {m['pbr']:.1f}배")
    if m["ev_ebitda"]:
        extra.append(f"EV/EBITDA {m['ev_ebitda']:.1f}배")
    if m["fcf_yield"] is not None:
        extra.append(f"FCF 수익률 {m['fcf_yield'] * 100:.1f}%")
    if m["dividend_yield"]:
        extra.append(f"배당 수익률 {m['dividend_yield'] * 100:.1f}%")
    if extra:
        insights.append(", ".join(extra))
    insights += v.warnings
    return Page(title=f"가치평가: {v.name}", asof=today or date.today(), subtitle=f"{v.key.split(':', 1)[1]}, 주가 {v.price_date}",
                lead=lead, figures=figures, table=table, charts=charts, insights=insights[:5],
                sources=[Source(name="재무", method=SOURCE_KO.get(v.source, v.source)), Source(name="주가", method="일별 종가 (분할 조정)")])


def build_compare(rows: list[dict], today: date | None = None) -> Page:
    ok = [r for r in rows if "error" not in r]
    table = Table(
        title="종목 비교", note="최근 회계연도 재무, 현재 주가",
        columns=[Column(key="name", label="종목"), Column(key="per", label="PER", format="x"), Column(key="per_median", label="과거 PER 중앙값", format="x"),
                 Column(key="pbr", label="PBR", format="x"), Column(key="ev_ebitda", label="EV/EBITDA", format="x"),
                 Column(key="fcf_yield", label="FCF 수익률", format="pct"), Column(key="roe", label="ROE", format="pct"),
                 Column(key="op_margin", label="영업이익률", format="pct"), Column(key="revenue_cagr", label="매출 성장(연)", format="signed_pct", tone_by_sign=True)],
        rows=[{**r, "fcf_yield": None if r["fcf_yield"] is None else r["fcf_yield"] * 100,
               "revenue_cagr": None if r["revenue_cagr"] is None else r["revenue_cagr"] * 100} for r in ok],
    )
    cheap = [r for r in ok if r["per"] and r["per_median"]]
    lead = f"{len(ok)}개 비교."
    figures = []
    if cheap:
        best = min(cheap, key=lambda r: r["per"] / r["per_median"])
        figures.append(Figure(key="disc", label="과거 대비", value=(best["per"] / best["per_median"] - 1) * 100, format="signed_pct"))
        lead += f" 자기 과거 PER 대비 가장 낮은 종목은 {best['name']} ({{disc}})."
    charts = [Chart(kind="hbar", title="PER, 과거 중앙값 대비", format="signed_pct", note="0 보다 낮으면 자기 과거보다 싸게 거래",
                    data=[{"label": r["name"], "value": round((r["per"] / r["per_median"] - 1) * 100, 1)} for r in cheap])] if cheap else []
    insights = [f"{r['name']}: {r['error']}" for r in rows if "error" in r][:3]
    insights.append("PER 은 업종마다 수준이 달라 같은 업종끼리, 또는 자기 과거와 비교")
    return Page(title="가치평가 비교", asof=today or date.today(), lead=lead, figures=figures, table=table, charts=charts,
                insights=insights[:5], sources=[Source(name="재무", method="SEC, DART, Yahoo"), Source(name="주가", method="일별 종가")])
