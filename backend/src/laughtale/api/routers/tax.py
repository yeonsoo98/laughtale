"""절세 API: 개인 정보, 연간 점검, 한 장 요약, 세법 기준표."""

from dataclasses import asdict
from datetime import date

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select

from laughtale.auth.deps import CurrentUser, SessionDep
from laughtale.db.models import TaxProfile
from laughtale.modules.tax import onepage
from laughtale.modules.tax.engine import load_rules
from laughtale.modules.tax.service import load_report
from laughtale.poneglyph import Page

router = APIRouter(prefix="/tax", tags=["tax"])


def _year(year: int | None) -> int:
    y = year or date.today().year
    if not 2020 <= y <= date.today().year + 1:
        raise HTTPException(422, "연도 범위 밖")
    return y


class ProfileIO(BaseModel):
    year: int
    birth_year: int | None = Field(default=None, ge=1900, le=2100)
    gross_salary: float | None = Field(default=None, ge=0)  # 총급여 (연봉에서 비과세 수당 제외)
    comprehensive_income: float | None = Field(default=None, ge=0)  # 종합소득금액 (근로소득 외 소득이 있을 때)
    salary_only: bool = True


@router.get("/profile", response_model=ProfileIO)
def get_profile(user: CurrentUser, db: SessionDep, year: int | None = None):
    y = _year(year)
    p = db.scalar(select(TaxProfile).where(TaxProfile.user_id == user.id))
    d = ((p.years or {}).get(str(y)) or {}) if p else {}
    return ProfileIO(year=y, birth_year=p.birth_year if p else None, **d)


@router.put("/profile", response_model=ProfileIO)
def put_profile(body: ProfileIO, user: CurrentUser, db: SessionDep):
    _year(body.year)
    p = db.scalar(select(TaxProfile).where(TaxProfile.user_id == user.id))
    if not p:
        p = TaxProfile(user_id=user.id, years={})
        db.add(p)
    p.birth_year = body.birth_year
    years = dict(p.years or {})
    years[str(body.year)] = body.model_dump(exclude={"year", "birth_year"})
    p.years = years  # JSON 열은 새 객체를 넣어야 변경 감지
    db.commit()
    return body


@router.get("/report")
def report(user: CurrentUser, db: SessionDep, year: int | None = None, page: bool = False):
    """page=true: 같은 계산 결과로 만든 한 장 요약도 함께 (시세가 두 번 조회되어 숫자가 어긋나지 않게)."""
    y = _year(year)
    r = load_report(db, user.id, y)
    out = asdict(r)
    out["items"] = [{**asdict(i), "room": i.room, "used_pct": i.used_pct} for i in r.items]
    if page:
        out["page"] = onepage.build(r, load_rules(y)).model_dump(mode="json")
    return out


@router.get("/onepage", response_model=Page)
def tax_onepage(user: CurrentUser, db: SessionDep, year: int | None = None):
    y = _year(year)
    return onepage.build(load_report(db, user.id, y), load_rules(y))


@router.get("/rules")
def rules_table(year: int | None = None):
    """세법 기준표 (로그인 불필요, 공개 정보). 항목별 확인 수준과 출처."""
    r = load_rules(_year(year))
    sections = []
    for key, v in r.items():
        if not isinstance(v, dict) or "verified" not in v:
            continue
        values = {k: x for k, x in v.items() if k not in ("verified", "sources", "note", "method")}
        sections.append({"key": key, "verified": v["verified"], "values": values, "note": v.get("note") or v.get("method", ""),
                         "sources": v.get("sources") or []})
    return {"year": r["year"], "checked": r.get("checked"), "meta": r["meta"], "sections": sections}
