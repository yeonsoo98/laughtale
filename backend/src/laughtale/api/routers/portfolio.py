from datetime import date

from fastapi import APIRouter
from sqlalchemy import select

from laughtale.auth.deps import CurrentUser, SessionDep
from laughtale.db.models import PoneglyphRecord
from laughtale.modules.portfolio import onepage
from laughtale.modules.portfolio.valuation import load_history, load_portfolio
from laughtale.poneglyph import Page

router = APIRouter(prefix="/portfolio", tags=["portfolio"])


@router.get("/holdings")
def holdings(user: CurrentUser, db: SessionDep):
    v = load_portfolio(db, user.id)
    out = []
    for h in v.holdings:
        a, acc = v.assets[h.asset_id], v.accounts[h.account_id]
        out.append({
            "account_id": acc.id, "account": acc.name, "account_type": acc.account_type,
            "asset_id": a.id, "name": a.name, "symbol": a.symbol, "provider": a.provider,
            "asset_class": a.asset_class, "currency": a.currency,
            **{k: getattr(h, k) for k in ("quantity", "avg_price", "last_price", "fx_now", "value_krw",
                                          "cost_krw", "pnl_krw", "return_pct", "realized_krw", "dividends_krw",
                                          "price_effect_krw", "fx_effect_krw")},
        })
    return {"holdings": out, "missing_prices": v.missing_prices}


@router.get("/onepage", response_model=Page)
def portfolio_onepage(user: CurrentUser, db: SessionDep):
    return onepage.build(load_portfolio(db, user.id), history=load_history(db, user.id))


@router.post("/onepage/save", status_code=201)
def save_onepage(user: CurrentUser, db: SessionDep):
    """오늘의 한 장 요약을 기록으로 저장 (같은 날 다시 저장하면 덮어씀)."""
    page = onepage.build(load_portfolio(db, user.id), history=load_history(db, user.id))
    rec = db.scalar(select(PoneglyphRecord).where(
        PoneglyphRecord.user_id == user.id, PoneglyphRecord.kind == "portfolio",
        PoneglyphRecord.asof == date.today()))
    spec = page.model_dump(mode="json")
    if rec:
        rec.spec, rec.title = spec, page.title
    else:
        rec = PoneglyphRecord(user_id=user.id, kind="portfolio", title=page.title, asof=page.asof, spec=spec)
        db.add(rec)
    db.commit()
    return {"id": rec.id, "asof": rec.asof}


@router.get("/history")
def history(user: CurrentUser, db: SessionDep):
    """일별 평가액, 투입 원금, 시간가중 지수(시작 100) 와 기간 수익률."""
    h = load_history(db, user.id)
    if h is None:
        return {"points": [], "returns": {}}
    return {"points": [{"date": d.date().isoformat(), "value": round(r["value"]), "invested": round(r["invested"]),
                        "index": round(r["index"], 4)} for d, r in h.frame.iterrows()],
            "returns": h.returns}
