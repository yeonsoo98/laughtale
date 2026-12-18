"""배우기, 금리, 거시경제 화면용 API. 계산과 공개 지표는 로그인 없이 (정보 제공 화면)."""

from datetime import date, timedelta

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from laughtale.auth.deps import SessionDep
from laughtale.data.base import DataProviderError
from laughtale.data.prices import get_bars
from laughtale.data.providers.datagokr import GOLD
from laughtale.modules.tax.engine import load_rules
from laughtale.modules.tax.gold import compare

public = APIRouter(prefix="/public", tags=["learn"])


def krx_gold_price(db) -> tuple[float, str] | None:
    """KRX 금 1g 최근 종가와 그 날짜. 키가 없거나 실패하면 None."""
    try:
        bars = get_bars(db, "datagokr", GOLD, date.today() - timedelta(days=14))
    except (DataProviderError, KeyError):
        return None
    return (bars[-1].close, bars[-1].date.isoformat()) if bars else None


class GoldIn(BaseModel):
    amount: float = Field(default=10_000_000, ge=100_000, le=10_000_000_000)
    years: int = Field(default=5, ge=1, le=40)
    annual_return: float = Field(default=0.05, ge=-0.3, le=0.5)
    etf_fee: float | None = Field(default=None, ge=0, le=0.02)
    isa_low_income: bool = False


@public.post("/gold/compare")
def gold_compare(body: GoldIn, db: SessionDep):
    """금을 어디서 사면 세금이 적은가. 입력값은 저장하지 않음."""
    price = krx_gold_price(db)
    try:
        out = compare(body.amount, body.years, body.annual_return, load_rules(date.today().year),
                      isa_low_income=body.isa_low_income, etf_fee=body.etf_fee, price_per_g=price[0] if price else None)
    except (ValueError, KeyError) as e:
        raise HTTPException(422, str(e)) from e
    out["price"] = {"per_g": price[0], "date": price[1], "source": "공공데이터포털 금융위원회 일반상품시세 (한국거래소)"} if price else None
    return out
