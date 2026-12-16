"""분석 모듈 API (가치평가, 절세). 모듈 로직은 modules/ 에 있고 여기는 입출력만."""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from laughtale.auth.deps import CurrentUser
from laughtale.billing.plans import requires
from laughtale.modules.tax.engine import pension_tax_credit
from laughtale.modules.valuation.dcf import dcf

router = APIRouter(tags=["analysis"])


class DcfIn(BaseModel):
    fcf_base: float
    growth: list[float]
    discount_rate: float
    terminal_growth: float
    net_debt: float
    shares: float


@router.post("/valuation/dcf", dependencies=[Depends(requires("valuation"))])
def valuation_dcf(body: DcfIn, _: CurrentUser):
    try:
        return dcf(**body.model_dump())
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


class PensionIn(BaseModel):
    pension_savings: float
    irp: float
    gross_salary: float
    year: int = 2026


@router.post("/tax/pension-credit", dependencies=[Depends(requires("tax"))])
def tax_pension(body: PensionIn, _: CurrentUser):
    return pension_tax_credit(body.pension_savings, body.irp, body.gross_salary, body.year)
