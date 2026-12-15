"""자산배분 백테스트 API. 단일 종목 이동평균 백테스트는 analysis 라우터의 POST /backtest."""

from datetime import date
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, field_validator

from laughtale.auth.deps import CurrentUser, SessionDep
from laughtale.data.registry import list_providers
from laughtale.db.models import PoneglyphRecord
from laughtale.modules.backtest import onepage, service
from laughtale.modules.backtest.presets import NAMES, PRESETS
from laughtale.modules.backtest.strategies import CASH
from laughtale.modules.backtest.whatif import whatif

router = APIRouter(prefix="/backtest", tags=["backtest"])
MAX_ASSETS = 15


@router.get("/presets")
def presets(_: CurrentUser):
    return {"presets": PRESETS, "names": NAMES}


class PortfolioIn(BaseModel):
    name: str = Field(default="내 전략", max_length=60)
    strategy: dict
    start: date
    end: date | None = None
    rebalance: Literal["none", "monthly", "quarterly", "semiannual", "annual"] = "monthly"
    fee_pct: float = Field(default=0.1, ge=0, le=2)  # 거래 금액 대비 % (수수료 + 호가 차이)
    initial: float = Field(default=10_000_000, gt=0)
    monthly: float = Field(default=0, ge=0)
    base: Literal["KRW", "USD"] = "KRW"
    benchmark: str | None = None
    save: bool = False

    @field_validator("benchmark")
    @classmethod
    def _bench(cls, v: str | None) -> str | None:
        if v:
            _check_key(v)
        return v or None


def _check_key(k: str) -> None:
    if k == CASH:
        return
    provider, _, symbol = k.partition(":")
    if provider not in {p.name for p in list_providers()} or provider == "fred" or not symbol:
        raise ValueError(f"종목 표기는 provider:symbol (예: yahoo:SPY): {k}")


def _keys(spec: dict) -> list[str]:
    keys = list((spec.get("weights") or {}).keys()) + list(spec.get("risk") or []) + list(spec.get("universe") or [])
    if spec.get("safe"):
        keys.append(spec["safe"])
    return keys


@router.post("/portfolio")
def run_portfolio(body: PortfolioIn, user: CurrentUser, db: SessionDep):
    keys = _keys(body.strategy)
    try:
        for k in keys:
            _check_key(k)
        if len(set(keys)) > MAX_ASSETS:
            raise ValueError(f"종목은 {MAX_ASSETS}개까지")
        if body.end and body.end <= body.start:
            raise ValueError("끝 날짜가 시작보다 빠름")
        result = service.run(db, body.strategy, body.start, body.end, body.rebalance, body.fee_pct / 100,
                             body.initial, body.monthly, body.base, body.benchmark)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    page = onepage.build(result, body.name, body.rebalance, body.fee_pct / 100)
    result["page"] = page.model_dump(mode="json")
    if body.save:
        rec = PoneglyphRecord(user_id=user.id, kind="backtest", title=page.title, asof=page.asof,
                              spec={**result["page"], "request": body.model_dump(mode="json", exclude={"save"})})
        db.add(rec)
        db.commit()
        result["record_id"] = rec.id
    return result


class WhatIfIn(BaseModel):
    keys: list[str] = Field(min_length=1, max_length=20)
    buy_date: date
    amount: float = Field(default=10_000_000, gt=0)
    base: Literal["KRW", "USD"] = "KRW"
    save: bool = False


@router.post("/whatif")
def run_whatif(body: WhatIfIn, user: CurrentUser, db: SessionDep):
    keys = list(dict.fromkeys(body.keys))
    try:
        for k in keys:
            _check_key(k)
            if k == CASH:
                raise ValueError("현금은 제외")
        result = whatif(db, keys, body.buy_date, body.amount, body.base)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    page = onepage.build_whatif(result)
    result["page"] = page.model_dump(mode="json")
    if body.save:
        rec = PoneglyphRecord(user_id=user.id, kind="whatif", title=page.title, asof=page.asof,
                              spec={**result["page"], "request": body.model_dump(mode="json", exclude={"save"})})
        db.add(rec)
        db.commit()
        result["record_id"] = rec.id
    return result
