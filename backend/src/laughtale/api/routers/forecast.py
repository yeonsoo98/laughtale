"""예측 검증 API (5단계) + 주도주 자리."""

from datetime import date

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from laughtale.auth.deps import CurrentUser, SessionDep
from laughtale.db.models import PoneglyphRecord
from laughtale.modules.forecast import models, onepage, service
from laughtale.modules.leaders import SCORERS

router = APIRouter(tags=["forecast"])


@router.get("/forecast/models")
def list_models(_: CurrentUser):
    return [{"id": k, "label": v[0]} for k, v in models.MODELS.items()]


class ForecastIn(BaseModel):
    key: str = Field(pattern=r"^(yahoo|krx|upbit):[A-Za-z0-9.\-=^]+$")
    model: str = "logistic"
    horizon: int = Field(default=21, ge=5, le=126)
    step: int = Field(default=63, ge=5, le=252)
    train_years: float | None = Field(default=None, ge=2, le=30)
    threshold: float = Field(default=0.5, ge=0.3, le=0.8)
    safe: str = "cash"
    fee_pct: float = Field(default=0.1, ge=0, le=2)
    use_market: bool = True
    start: date = date(1995, 1, 1)
    save: bool = False


@router.post("/forecast/walkforward")
def walkforward(body: ForecastIn, user: CurrentUser, db: SessionDep):
    try:
        r = service.run(db, body.key, body.horizon, body.model, body.step, body.train_years, body.threshold, body.safe,
                        body.fee_pct / 100, body.use_market, start=body.start)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    page = onepage.build(r)
    r["page"] = page.model_dump(mode="json")
    if body.save:
        rec = PoneglyphRecord(user_id=user.id, kind="forecast", title=page.title, asof=page.asof,
                              spec={**r["page"], "request": body.model_dump(mode="json", exclude={"save"})})
        db.add(rec)
        db.commit()
        r["record_id"] = rec.id
    return r


@router.get("/leaders")
def leaders(_: CurrentUser):
    """주도주: 알고리즘 정해지면 SCORERS 에 등록. 지금은 자리만."""
    return {"ready": bool(SCORERS), "scorers": [{"id": k, "label": s.label} for k, s in SCORERS.items()],
            "message": "주도주 찾기 알고리즘 준비 중 (기준 정한 뒤 구현)"}
