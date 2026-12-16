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
    rec = f"회복 {m['mdd_recovery']}" if m["mdd_recovery"] else "아직 회복 못함"
    insights = [
        f"최대 낙폭 {m['mdd'] * 100:.1f}%: {m['mdd_peak']} 고점에서 {m['mdd_trough']} 바닥, {rec}",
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


def build_whatif(r: dict, today: date | None = None) -> Page:
    unit = "won" if r["base"] == "KRW" else "usd"
    big = "won_compact" if r["base"] == "KRW" else "usd_compact"
    ok = [x for x in r["rows"] if "error" not in x]
    figures, lead = [], f"{r['buy_date']} 에 {{amt}} 씩 샀다면"
    figures.append(Figure(key="amt", label="종목별 매수 금액", value=r["amount"], format=big))
    if ok:
        best = ok[0]
        figures += [Figure(key="best", label="최고 수익률", value=best["return"] * 100, format="signed_pct", tone="up" if best["return"] > 0 else "down"),
                    Figure(key="best_v", label="지금 가치", value=best["value"], format=big),
                    Figure(key="tin", label="합계 투입", value=r["total_in"], format=big),
                    Figure(key="tnow", label="합계 지금", value=r["total_now"], format=big)]
        lead += f": 가장 많이 오른 건 {best['name']} ({{best}}, 지금 {{best_v}})."
        if len(ok) > 1:
            lead += " 전체 {tin} → {tnow}."
    else:
        lead += ": 계산 가능한 종목 없음."
    pct = lambda v: None if v is None else v * 100
    table = Table(
        title="종목별 결과", note=f"{r['base']} 기준, 배당 재투자 (Yahoo), 세금, 수수료 미반영",
        columns=[Column(key="name", label="종목"), Column(key="bought", label="매수일"),
                 Column(key="return", label="수익률", format="signed_pct", tone_by_sign=True, bar=True),
                 Column(key="local_return", label="현지 통화 수익률", format="signed_pct", tone_by_sign=True),
                 Column(key="fx_effect", label="환율 효과", format="signed_pct", tone_by_sign=True),
                 Column(key="value", label="지금 가치", format=unit), Column(key="cagr", label="연복리", format="signed_pct", tone_by_sign=True),
                 Column(key="mdd", label="중간 최대 낙폭", format="signed_pct", tone_by_sign=True),
                 Column(key="from_peak", label="고점 대비 지금", format="signed_pct", tone_by_sign=True)],
        rows=[{**x, **{k: pct(x[k]) for k in ("return", "local_return", "fx_effect", "cagr", "mdd", "from_peak")}} for x in ok],
    )
    top = [x["key"] for x in ok[:6]]
    line = [{"series": next(x["name"] for x in ok if x["key"] == k), "date": p["date"], "value": p[k]}
            for p in r["series"] for k in top if p.get(k) is not None]
    charts = [Chart(kind="line", title="평가액 추이", note="수익률 상위 6개", data=line, format=big)] if line else []
    insights = []
    worst = [x for x in ok if x["mdd"] < -0.3]
    if worst:
        w = min(worst, key=lambda x: x["mdd"])
        insights.append(f"중간에 가장 크게 빠진 종목: {w['name']} {w['mdd'] * 100:.0f}% (끝까지 들고 있었어야 이 결과)")
    fx = [x for x in ok if x["fx_effect"] is not None]
    if fx:
        avg = sum(x["fx_effect"] for x in fx) / len(fx)
        insights.append(f"환율 효과 {avg * 100:+.1f}% (매수일 대비 원/달러 변화만큼 원화 수익이 더해지거나 빠짐)")
    insights += [f"{x['name']}: {x['error']}" for x in r["rows"] if "error" in x]
    insights += r["notes"]
    return Page(title="그때 샀다면", asof=today or date.today(), subtitle=f"{r['buy_date']} 매수, 지금까지", lead=lead, figures=figures,
                table=table, charts=charts, insights=insights[:5],
                sources=[Source(name="가격", method="Yahoo 배당 재투자 가격, KRX 종가, Upbit")])
