"""절세 점검 → Poneglyph 한 장. 결론 한 줄 (챙길 수 있는 절세, 낼 세금), 한도 점검 표, 사용률 차트, 할 일."""

from datetime import date

from laughtale.modules.tax.report import TaxReport
from laughtale.poneglyph import Chart, Figure, Page, Source, Table
from laughtale.poneglyph.spec import Column

LEVEL_KO = {"official": "공식", "secondary": "보조"}


def build(report: TaxReport, rules: dict, today: date | None = None) -> Page:
    today = today or date.today()
    save = sum(i.saving for i in report.items)
    figures = [
        Figure(key="save", label="챙길 수 있는 절세", value=save, format="won", tone="up" if save > 0 else "neutral"),
        Figure(key="cgt", label="해외주식 양도세 예상", value=report.overseas_tax, format="won"),
        Figure(key="fin", label="금융소득", value=report.financial_income, format="won"),
    ]
    lead = (f"{report.year}년 지금 챙길 수 있는 절세 {{save}}, 다음 해 5월 신고할 해외주식 양도세 예상 {{cgt}}."
            if report.year == today.year else f"{report.year}년 해외주식 양도세 {{cgt}}, 금융소득 {{fin}}.")
    rows = [{"item": i.label, "used": round(i.used), "limit": i.limit, "room": i.room,
             "pct": round(i.used_pct, 1) if i.used_pct is not None else None, "action": i.action or i.note}
            for i in report.items]
    table = Table(
        title="올해 절세 한도 점검", note="사용률 100% 이상이면 과세 구간. 금액은 원화, 거래일 환율 기준",
        columns=[Column(key="item", label="항목", format="text"), Column(key="used", label="사용", format="won"),
                 Column(key="limit", label="기준", format="won"), Column(key="room", label="남은 여유", format="won"),
                 Column(key="pct", label="사용률", format="pct"), Column(key="action", label="할 일, 참고", format="text")],
        rows=rows,
    )
    charts = []
    pct_rows = [{"label": i.label, "value": round(i.used_pct, 1)} for i in report.items if i.used_pct is not None]
    if pct_rows:
        charts.append(Chart(kind="hbar", title="한도 사용률", note="100%를 넘으면 초과분부터 세금", data=pct_rows, format="pct"))
    actions = [i.action for i in sorted(report.items, key=lambda i: -i.saving) if i.action and i.saving > 0]
    insights = (actions + report.notes)[:5]
    sources = [Source(name="laughtale 거래 원장", method="선입선출, 거래일 환율")]
    for key in ("overseas_stock", "isa", "pension", "dividend"):
        for s in (rules.get(key, {}).get("sources") or [])[:1]:
            sources.append(Source(name=s["name"], method=LEVEL_KO.get(s.get("level", ""), "미확인"), url=s.get("url", "")))
    empty = "" if report.items else "계좌와 거래를 입력하면 절세 점검이 생김"
    return Page(title="올해 세금 한 장 요약", asof=today, subtitle=f"{report.year}년 귀속, 세법 확인일 {rules.get('checked', '')}",
                lead=lead, figures=figures, table=table, charts=charts, insights=insights, sources=sources, empty=empty)
