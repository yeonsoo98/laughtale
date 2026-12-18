"""포트폴리오 → Poneglyph 한 장 명세. 원칙: 결정에 필요한 것만 (총액, 수익, 비중, 쏠림)."""

from datetime import date

from laughtale.core.types import AccountType
from laughtale.data.fx import fx_label
from laughtale.modules.portfolio.allocation import LABEL, allocation_class, allocation_label
from laughtale.modules.portfolio.history import History
from laughtale.modules.portfolio.service import group_weights
from laughtale.modules.portfolio.valuation import PortfolioView
from laughtale.poneglyph import Chart, Figure, Page, Source, Table
from laughtale.poneglyph.spec import Column

ACCOUNT_KO = {
    AccountType.GENERAL: "일반", AccountType.ISA: "ISA", AccountType.IRP: "IRP",
    AccountType.PENSION_SAVINGS: "연금저축", AccountType.KRX_GOLD: "KRX 금현물", AccountType.CRYPTO: "코인 거래소", AccountType.OTHER: "기타",
}
TAX_ADVANTAGED = {AccountType.ISA, AccountType.IRP, AccountType.PENSION_SAVINGS}
CONCENTRATION_WARN = 50.0  # 한 자산군 비중이 이 % 를 넘으면 쏠림 경고


def build(view: PortfolioView, today: date | None = None, history: History | None = None) -> Page:
    today = today or date.today()
    held = [h for h in view.holdings if h.quantity > 0]
    realized = sum(h.realized_krw for h in view.holdings)
    dividends = sum(h.dividends_krw for h in view.holdings)
    sources = [Source(name="laughtale 거래 원장", method="이동평균법, 거래일 환율로 원화 취득원가"),
               Source(name="시세", method=f"yahoo, krx, upbit 최근 종가, 환율은 {fx_label()}")]
    if not held:
        return Page(title="내 자산 한 장 요약", asof=today, lead="보유 자산 없음",
                    empty="'계좌, 거래' 메뉴에서 계좌를 만들고 거래를 입력하면 여기에 한 장 요약이 생김",
                    sources=sources)

    total = sum(h.value_krw for h in held)
    cost = sum(h.cost_krw for h in held)
    pnl = total - cost
    ret = (total / cost - 1) * 100 if cost else 0.0
    cls = lambda h: LABEL[allocation_class(view.assets[h.asset_id])]
    acct = lambda h: ACCOUNT_KO.get(view.accounts[h.account_id].account_type, "기타")
    by_class = group_weights(held, cls)
    by_account = group_weights(held, acct)
    tax_adv = sum(h.value_krw for h in held if view.accounts[h.account_id].account_type in TAX_ADVANTAGED)

    figures = [
        Figure(key="total", label="총 평가액", value=total, format="won"),
        Figure(key="ret", label="원금 대비", value=ret, format="signed_pct", tone="up" if ret > 0 else "down" if ret < 0 else "neutral"),
        Figure(key="pnl", label="평가손익", value=pnl, format="won", tone="up" if pnl > 0 else "down" if pnl < 0 else "neutral"),
        Figure(key="top_class", label="비중 1위", value=by_class[0][0], format="text"),
        Figure(key="top_w", label="비중", value=by_class[0][2], format="pct"),
    ]
    lead = "총 평가액 {total}, 원금 대비 {ret} ({pnl}). 비중 1위는 {top_class} {top_w}."

    rows = []
    for h in sorted(held, key=lambda h: -h.value_krw):
        a = view.assets[h.asset_id]
        rows.append({
            "name": a.name or a.symbol, "account": view.accounts[h.account_id].name, "class": allocation_label(a),
            "value": round(h.value_krw), "weight": round(h.value_krw / total * 100, 1),
            "ret": round(h.return_pct, 1), "pnl": round(h.pnl_krw), "fx": round(h.fx_effect_krw),
        })
    foreign = [h for h in held if view.assets[h.asset_id].currency != "KRW"]
    fx_total = sum(h.fx_effect_krw for h in foreign)
    table = Table(
        title="보유 종목", note="평가액 큰 순. 수익률은 원화 기준 (환율 효과 포함)",
        columns=[
            Column(key="name", label="종목"), Column(key="account", label="계좌"), Column(key="class", label="자산군"),
            Column(key="value", label="평가액", format="won"), Column(key="weight", label="비중", format="pct"),
            Column(key="ret", label="수익률", format="signed_pct", tone_by_sign=True, bar=True),
            Column(key="pnl", label="평가손익", format="won", tone_by_sign=True),
            *([Column(key="fx", label="그중 환율 효과", format="won", tone_by_sign=True)] if foreign else []),
        ],
        rows=rows,
        total={"name": "합계", "value": round(total), "weight": 100.0, "ret": round(ret, 1), "pnl": round(pnl), "fx": round(fx_total)},
    )
    charts = [
        Chart(kind="hbar", title="자산군 비중", format="pct", data=[{"label": g, "value": round(w, 1)} for g, _, w in by_class]),
        Chart(kind="hbar", title="계좌 유형 비중", format="pct", data=[{"label": g, "value": round(w, 1)} for g, _, w in by_account]),
    ]

    insights = []
    if by_class[0][2] > CONCENTRATION_WARN:
        insights.append(f"{by_class[0][0]} 비중 {by_class[0][2]:.0f}%로 한 자산군에 쏠림 (기준 {CONCENTRATION_WARN:.0f}%)")
    insights.append(f"절세 계좌(ISA, IRP, 연금저축) 비중 {tax_adv / total * 100:.0f}%")
    if foreign:
        price_total = sum(h.price_effect_krw for h in foreign)
        insights.append(f"외화 자산 평가손익 {price_total + fx_total:+,.0f}원 = 가격 {price_total:+,.0f}원, 환율 {fx_total:+,.0f}원")
    if realized or dividends:
        insights.append(f"누적 실현손익 {realized:,.0f}원, 세후 배당 {dividends:,.0f}원")
    if view.missing_prices:
        insights.append("시세를 못 받아 마지막 거래가로 평가: " + ", ".join(view.missing_prices[:3]))

    if history is not None and len(history.frame) >= 2:
        charts.insert(0, _history_chart(history))
        rs = [f"{k} {v:+.1f}%" for k, v in history.returns.items() if v is not None]
        figures += [Figure(key=f"period_{i}", label=k, value=v, format="signed_pct", tone="up" if v > 0 else "down" if v < 0 else "neutral")
                    for i, (k, v) in enumerate(history.returns.items()) if v is not None]
        insights.insert(0, "기간 수익률(입출금 효과 제외): " + ", ".join(rs))
    return Page(title="내 자산 한 장 요약", asof=today, subtitle=f"계좌 {len(view.accounts)}개, 종목 {len(rows)}개, 원화 기준",
                lead=lead, figures=figures, table=table, charts=charts, insights=insights[:5], sources=sources)


def _history_chart(history: History) -> Chart:
    f = history.frame
    if len(f) > 800:  # 길면 주 단위로 (마지막 날은 유지)
        f = f.resample("W").last().combine_first(f.tail(1))
    data = []
    for d, row in f.iterrows():
        day = d.date().isoformat()
        data.append({"series": "평가액", "date": day, "value": round(row["value"])})
        data.append({"series": "투입 원금", "date": day, "value": round(row["invested"])})
    return Chart(kind="line", title="평가액과 투입 원금", note="투입 원금 = 매수 금액 합계 - 매도, 배당으로 받은 돈",
                 data=data, format="won")
