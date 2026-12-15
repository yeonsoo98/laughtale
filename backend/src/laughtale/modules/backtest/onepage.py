"""백테스트 결과 → Poneglyph 한 장. 결론 한 줄, 전략과 기준 비교 표, 성장, 낙폭, 연도별 수익률."""

from datetime import date

from laughtale.poneglyph import Chart, Figure, Page, Source, Table
from laughtale.poneglyph.spec import Column

REBAL_KO = {"none": "안 함", "monthly": "매월", "quarterly": "분기", "semiannual": "반기", "annual": "매년"}


def _row(name: str, m: dict, final: float) -> dict:
    return {"name": name, "cagr": m["cagr"] * 100, "mdd": m["mdd"] * 100, "vol": m["vol"] * 100,
            "sharpe": round(m["sharpe"], 2), "worst": (m["worst_year"] or 0) * 100, "final": final}


def build(result: dict, title: str, rebalance: str, fee_rate: float, today: date | None = None) -> Page:
    m, b = result["metrics"], result.get("benchmark")
    figures = [
        Figure(key="cagr", label="연복리", value=m["cagr"] * 100, format="signed_pct", tone="up" if m["cagr"] > 0 else "down"),
        Figure(key="mdd", label="최대 낙폭", value=m["mdd"] * 100, format="signed_pct", tone="down"),
    ]
    lead = f"{title}: 연복리 {{cagr}}, 최대 낙폭 {{mdd}}."
    rows = [_row(title, m, result["final_value"])]
    if b:
        bm = b["metrics"]
        figures += [Figure(key="bcagr", label="기준 연복리", value=bm["cagr"] * 100, format="signed_pct"),
                    Figure(key="bmdd", label="기준 최대 낙폭", value=bm["mdd"] * 100, format="signed_pct")]
        lead += f" 같은 기간 {b['name']}는 {{bcagr}}, {{bmdd}}."
        rows.append(_row(f"기준: {b['name']}", bm, b["final_value"]))
    table = Table(
        title="전략과 기준 비교", note=f"{m['start']} ~ {m['end']} ({m['years']}년), {result['base']} 기준, 세금 미반영",
        columns=[Column(key="name", label="", format="text"), Column(key="cagr", label="연복리", format="signed_pct", tone_by_sign=True),
                 Column(key="mdd", label="최대 낙폭", format="signed_pct", tone_by_sign=True), Column(key="vol", label="변동성", format="pct"),
                 Column(key="sharpe", label="샤프", format="number"), Column(key="worst", label="최악의 해", format="signed_pct", tone_by_sign=True),
                 Column(key="final", label="최종 평가액", format="won")],
        rows=rows,
    )
    growth, dd = [], []
    for p in result["series"]:
        growth.append({"series": title, "date": p["date"], "value": p["index"]})
        dd.append({"series": title, "date": p["date"], "value": round(p["drawdown"] * 100, 2)})
        if b and p.get("bench_index") is not None:
            growth.append({"series": b["name"], "date": p["date"], "value": p["bench_index"]})
            dd.append({"series": b["name"], "date": p["date"], "value": round(p["bench_drawdown"] * 100, 2)})
    charts = [
        Chart(kind="line", title="성장 (시작 1)", note="적립금 효과를 뺀 시간가중 지수", data=growth, format="number"),
        Chart(kind="line", title="낙폭 (%)", note="직전 고점 대비", data=dd, format="number"),
        Chart(kind="hbar", title="연도별 수익률", note="첫해, 마지막 해는 부분 연도",
              data=[{"label": y, "value": round(v * 100, 1)} for y, v in m["yearly"].items()], format="signed_pct"),
    ]
    rec = m["mdd_recovery"] or "아직 회복 못함"
    insights = [
        f"최대 낙폭 {m['mdd'] * 100:.1f}%: {m['mdd_peak']} 고점에서 {m['mdd_trough']} 바닥, 회복 {rec}",
        f"고점을 회복하지 못한 가장 긴 기간 {m['longest_underwater_days']:,}일",
        (f"리밸런싱 {REBAL_KO.get(rebalance, rebalance)} ({result['rebalances']}회), 연평균 회전율 {result['turnover_per_year'] * 100:.0f}%, "
         f"수수료 합계 {result['fees']:,.0f}원 (거래 금액의 {fee_rate * 100:.2f}%)"),
    ]
    if result["contributed"] > (result["series"][0]["contributed"] or 0):
        insights.append(f"총 투입 {result['contributed']:,.0f}원 → 최종 {result['final_value']:,.0f}원")
    insights += result["notes"]
    return Page(title=f"백테스트: {title}", asof=today or date.today(), subtitle=f"{m['start']} ~ {m['end']}",
                lead=lead, figures=figures, table=table, charts=charts, insights=insights[:5],
                sources=[Source(name="가격", method="Yahoo 배당 재투자 가격, KRX 종가, Upbit"),
                         Source(name="방식", method="일 단위 시뮬레이션, 전날까지 정보로 결정하고 그날 종가 체결")])
