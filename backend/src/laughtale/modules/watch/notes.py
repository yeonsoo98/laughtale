"""판단 기록 채점: 기록한 뒤 주가가 적정주가에 닿았는지, 그 뒤 수익률. 전체는 Poneglyph 한 장."""

from datetime import date

from laughtale.poneglyph import Chart, Figure, Page, Source, Table
from laughtale.poneglyph.spec import Column


def grade(note: dict, closes: list[tuple[date, float]]) -> dict:
    """note: price_at, fair, created (date). closes: 기록일 이후 종가.

    싸다는 판단 (적정주가 > 그때 가격) → 이후 종가가 적정주가 이상이면 도달
    비싸다는 판단 (적정주가 < 그때 가격) → 이후 종가가 적정주가 이하이면 도달
    """
    after = [(d, c) for d, c in closes if d >= note["created"]]
    now = closes[-1][1] if closes else None  # 기록 당일엔 그날 봉이 아직 없을 수 있음 → 최근 종가
    out = {"now": now, "reached": None, "ret": None, "gap": None,
           "view": "싸다" if note["fair"] > note["price_at"] else "비싸다"}
    if now is None:
        return out
    out["ret"] = (now / note["price_at"] - 1) * 100
    out["gap"] = (note["fair"] / now - 1) * 100
    up = note["fair"] > note["price_at"]
    for d, c in after:
        if (up and c >= note["fair"]) or (not up and c <= note["fair"]):
            out["reached"] = d.isoformat()
            break
    return out


def build(rows: list[dict], today: date | None = None) -> Page:
    today = today or date.today()
    if not rows:
        return Page(title="내 멀티플 판단 기록", asof=today, lead="기록 없음.",
                    empty="관심 종목 표에서 '계산' 을 열고 배수를 정한 뒤 '지금 판단 기록'")
    graded = [r for r in rows if r.get("ret") is not None]
    hit = [r for r in graded if r.get("reached")]
    figures = [Figure(key="n", label="기록", value=len(rows), format="number"),
               Figure(key="hit", label="적정주가 도달", value=len(hit), format="number", tone="up" if hit else "neutral")]
    lead = "판단 {n}건 중 {hit}건이 적정주가에 도달."
    if graded:
        avg = sum(r["ret"] for r in graded) / len(graded)
        cheap = [r for r in graded if r["view"] == "싸다"]
        figures.append(Figure(key="avg", label="기록 후 평균 수익률", value=avg, format="signed_pct", tone="up" if avg > 0 else "down"))
        lead += " 기록 뒤 평균 {avg}."
        if cheap:
            right = sum(1 for r in cheap if r["ret"] > 0)
            figures.append(Figure(key="right", label="싸다고 본 종목 중 오른 비율", value=right / len(cheap) * 100, format="pct"))
            lead += " 싸다고 본 종목 중 {right} 가 오름."
    table = Table(title="판단별 결과", note="도달: 싸다고 봤으면 적정주가 이상, 비싸다고 봤으면 이하로 간 첫 날",
                  columns=[Column(key="date", label="기록일"), Column(key="name", label="종목"), Column(key="method_ko", label="방식"),
                           Column(key="multiple", label="준 배수", format="x"), Column(key="view", label="판단"),
                           Column(key="ret", label="기록 후 수익률", format="signed_pct", tone_by_sign=True, bar=True),
                           Column(key="gap", label="적정주가까지", format="signed_pct", tone_by_sign=True),
                           Column(key="reached_txt", label="도달"), Column(key="memo", label="이유")],
                  rows=rows)
    charts = [Chart(kind="hbar", title="기록 후 수익률", format="signed_pct",
                    data=[{"label": f"{r['name']} ({r['date'][5:]})", "value": round(r["ret"], 1)} for r in sorted(graded, key=lambda r: -r["ret"])])] if graded else []
    return Page(title="내 멀티플 판단 기록", asof=today, lead=lead, figures=figures, table=table, charts=charts,
                sources=[Source(name="판단", method="관심 종목 '계산' 에서 직접 기록"), Source(name="주가", method="일별 종가")])
