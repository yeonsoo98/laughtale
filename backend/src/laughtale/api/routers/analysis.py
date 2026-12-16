"""분석 모듈 API (백테스트, 가치평가, 절세). 모듈 로직은 modules/ 에 있고 여기는 입출력만."""

from datetime import date

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from laughtale.auth.deps import CurrentUser, SessionDep
from laughtale.billing.plans import requires
from laughtale.data.base import DataProviderError
from laughtale.data.prices import get_bars
from laughtale.modules.backtest.engine import buy_and_hold, run_backtest, sma_cross
from laughtale.modules.tax.engine import pension_tax_credit
from laughtale.modules.valuation.dcf import dcf

router = APIRouter(tags=["analysis"])


class BacktestIn(BaseModel):
    provider: str
    symbol: str
    start: date
    strategy: str = "sma_cross"  # sma_cross | buy_and_hold
    fast: int = 20
    slow: int = 60


@router.post("/backtest", dependencies=[Depends(requires("backtest"))])
def backtest(body: BacktestIn, _: CurrentUser, db: SessionDep):
    try:
        bars = get_bars(db, body.provider, body.symbol, body.start)
    except (KeyError, DataProviderError) as e:
        raise HTTPException(502, str(e)) from e
    if len(bars) < body.slow + 2:
        raise HTTPException(400, "데이터 부족")
    close = pd.Series([b.close for b in bars], index=pd.to_datetime([b.date for b in bars]))
    strat = sma_cross(body.fast, body.slow) if body.strategy == "sma_cross" else buy_and_hold()
    res = run_backtest(close, strat, periods_per_year=365 if body.provider == "upbit" else 252)
    bench = run_backtest(close, buy_and_hold(), periods_per_year=365 if body.provider == "upbit" else 252)
    return {
        "cagr": res.cagr, "mdd": res.mdd, "sharpe": res.sharpe, "trades": res.trades,
        "benchmark": {"cagr": bench.cagr, "mdd": bench.mdd, "sharpe": bench.sharpe},
        "equity": [{"date": d.date().isoformat(), "strategy": float(v), "benchmark": float(b)}
                   for (d, v), b in zip(res.equity.items(), bench.equity.values)],
    }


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
