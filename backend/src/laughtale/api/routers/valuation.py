"""가치평가 API: 한 종목 분석 (가정 조절), 여러 종목 비교, 결과 기록 저장."""

from dataclasses import asdict

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from laughtale.auth.deps import CurrentUser, SessionDep
from laughtale.data.fundamentals.base import FundamentalsError
from laughtale.db.models import PoneglyphRecord
from laughtale.modules.valuation import onepage
from laughtale.modules.valuation.service import Assumptions, analyze, compare

router = APIRouter(prefix="/valuation", tags=["valuation"])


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
