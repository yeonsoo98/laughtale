"""가치평가 API: 한 종목 분석 (가정 조절), 여러 종목 비교, 결과 기록 저장."""

import re
from dataclasses import asdict
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from laughtale.api.routers.watch import company_data
from laughtale.auth.deps import CurrentUser, SessionDep
from laughtale.data.fundamentals.base import FundamentalsError
from laughtale.db.models import PoneglyphRecord
from laughtale.modules.backtest.service import currency_of
from laughtale.modules.valuation import onepage
from laughtale.modules.valuation.service import Assumptions, analyze, compare
from laughtale.modules.watch.board import valuation as eps_valuation
from laughtale.modules.watch.easy import judge
from laughtale.modules.watch.multiples import per_band

router = APIRouter(prefix="/valuation", tags=["valuation"])


@router.get("/easy")
def easy(provider: Literal["yahoo", "krx", "upbit"], symbol: str, _: CurrentUser, db: SessionDep):
    """지금 가격이 적당한지: 과거 이 회사가 받던 가격 범위와 비교."""
    if not re.fullmatch(r"[A-Za-z0-9.^=\-]{1,20}", symbol):
        raise HTTPException(422, "종목 코드 확인 필요")
    if provider == "upbit":
        return judge(0, None, None, {})
    data, hist, closes = company_data(db, provider, symbol)
    ccy, price = currency_of(f"{provider}:{symbol}"), closes[-1][1]
    band = per_band(hist.get("eps") or [], closes, ccy)
    est = (data.get("estimate") or {}).get("+1y") or {}
    return {"price": price, "currency": ccy, "price_date": closes[-1][0].isoformat(), "from": band.get("from"), "analysts": est.get("n"),
            **judge(price, eps_valuation(price, data, None, "+1y")["eps_ttm"], est.get("avg"), band)}


class AnalyzeIn(BaseModel):
    key: str = Field(pattern=r"^(yahoo|krx):[A-Za-z0-9.\-]+$")
    discount_rate: float | None = Field(default=None, gt=0, lt=0.5)
    terminal_growth: float | None = Field(default=None, ge=-0.05, lt=0.1)
    growth: float | None = Field(default=None, ge=-0.5, le=1.0)
    years: int = Field(default=10, ge=3, le=20)
    high_years: int = Field(default=5, ge=1, le=20)
    fcf_base: float | None = None
    save: bool = False


@router.post("/analyze")
def analyze_one(body: AnalyzeIn, user: CurrentUser, db: SessionDep):
    a = Assumptions(**body.model_dump(exclude={"key", "save"}))
    a.high_years = min(a.high_years, a.years)
    try:
        v = analyze(db, body.key, a)
    except (FundamentalsError, ValueError) as e:
        raise HTTPException(422, str(e)) from e
    page = onepage.build(v)
    out = {**asdict(v), "page": page.model_dump(mode="json")}
    if body.save:
        rec = PoneglyphRecord(user_id=user.id, kind="valuation", title=page.title, asof=page.asof,
                              spec={**out["page"], "request": body.model_dump(exclude={"save"})})
        db.add(rec)
        db.commit()
        out["record_id"] = rec.id
    return out


class CompareIn(BaseModel):
    keys: list[str] = Field(min_length=2, max_length=10)


@router.post("/compare")
def compare_many(body: CompareIn, _: CurrentUser, db: SessionDep):
    rows = compare(db, list(dict.fromkeys(body.keys)))
    return {"rows": rows, "page": onepage.build_compare(rows).model_dump(mode="json")}
