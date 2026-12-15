"""예측 검증 → Poneglyph 한 장. 결론에 기준선 대비 차이와 우연일 가능성을 먼저 (과장 금지)."""

from datetime import date

from laughtale.poneglyph import Chart, Figure, Page, Source, Table
from laughtale.poneglyph.spec import Column


def verdict(s: dict) -> str:
    if s["p_value"] < 0.05 and s["edge"] > 0:
        return "기준선보다 높고 우연으로 보기 어려움 (그래도 과거 구간 한정)"
    if s["edge"] > 0:
        return "기준선보다 조금 높지만 우연과 구분 안 됨"
    return "기준선보다 낮거나 같음 → 예측력 근거 없음"


def build(r: dict, today: date | None = None) -> Page:
    s, m = r["score"], r["metrics"]
    figures = [
        Figure(key="hit", label="적중률", value=s["hit"] * 100, format="pct"),
        Figure(key="base", label="기준선 적중률", value=s["base_hit"] * 100, format="pct"),
        Figure(key="p", label="우연일 확률", value=round(s["p_value"], 3), format="number"),
        Figure(key="cagr", label="신호 전략 연복리", value=m["model"]["cagr"] * 100, format="signed_pct"),
        Figure(key="hold", label="보유 연복리", value=m["hold"]["cagr"] * 100, format="signed_pct"),
    ]
    lead = (f"{r['model_label']} {r['horizon']}거래일 방향 적중률 {{hit}}, 다수 쪽만 찍는 기준선 {{base}} (우연일 확률 {{p}}). "
            "신호대로 사고팔면 연복리 {cagr}, 계속 보유 {hold}.")
    lbl = {"model": f"모델 ({r['model_label']})", "momentum": "기준: 12개월 추세", "hold": "기준: 계속 보유"}
    sm = r["score_momentum"]
    rows = []
    for k in ("model", "momentum", "hold"):
        sc = s if k == "model" else sm if k == "momentum" else None
        rows.append({"name": lbl[k], "hit": sc["hit"] * 100 if sc else s["base_rate"] * 100,
                     "auc": sc.get("auc") if sc else None, "cagr": m[k]["cagr"] * 100, "mdd": m[k]["mdd"] * 100,
                     "sharpe": round(m[k]["sharpe"], 2)})
    table = Table(title="모델과 기준선", note=f"{r['start']} ~ {r['end']} 표본 외 예측만, 거래 비용 반영, 세금 미반영",
                  columns=[Column(key="name", label=""), Column(key="hit", label="적중률", format="pct"),
                           Column(key="auc", label="AUC", format="number"), Column(key="cagr", label="연복리", format="signed_pct", tone_by_sign=True),
                           Column(key="mdd", label="최대 낙폭", format="signed_pct", tone_by_sign=True), Column(key="sharpe", label="샤프", format="number")],
                  rows=rows)
    growth = []
    for p in r["series"]:
        for k in ("model", "momentum", "hold"):
            growth.append({"series": lbl[k], "date": p["date"], "value": p[k]})
    roll = []
    for p in r["rolling"]:
        roll += [{"series": "모델", "date": p["date"], "value": p["hit"]}, {"series": "기준선", "date": p["date"], "value": p["base"]}]
    fic = [{"label": r["labels"].get(k, k), "value": round(v, 3)} for k, v in list(r["feature_ic"].items())[:8]]
    charts = [
        Chart(kind="line", title="신호 전략 성장 (시작 1)", note=f"상승 확률 {r['threshold'] * 100:.0f}% 넘으면 보유, 아니면 {r['safe_name']}", data=growth),
        Chart(kind="line", title="최근 1년 적중률 (%)", note="모델이 기준선 위에 꾸준히 있어야 의미", data=roll),
        Chart(kind="hbar", title="피처별 정보계수", note="피처 하나와 이후 수익률의 순위 상관 (-1~1). 0.05 아래면 관계 약함, 음수는 반대 방향",
              format="number", data=fic),
    ]
    now = r["signal_now"]
    insights = [
        f"판단: {verdict(s)}",
        f"지금 신호 ({now['asof']} 기준): 향후 {r['horizon']}거래일 상승 확률 {now['prob'] * 100:.0f}%",
        f"유효 표본 약 {s['n_eff']}개 (겹치는 기간을 빼면), 재학습 {r['folds']}번, 보유 비중 {s['long_share'] * 100:.0f}%",
        "과거에 맞았던 패턴이 앞으로도 맞는다는 보장 없음. 투자 판단의 보조 자료로만",
    ] + r["notes"]
    return Page(title=f"예측 검증: {r['name']}", asof=today or date.today(), subtitle=f"{r['horizon']}거래일 방향, {r['model_label']}",
                lead=lead, figures=figures, table=table, charts=charts, insights=insights[:5],
                sources=[Source(name="가격", method="배당 재투자 가격 (Yahoo), KRX 종가"),
                         Source(name="방식", method="워크포워드 (라벨 확정 표본만 학습), 전날 신호로 다음 날 체결")])
