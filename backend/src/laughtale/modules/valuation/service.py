"""가치평가 실행: 재무 + 주가 → 배수, 과거 범위, DCF, 역DCF, 민감도. 가정은 기본값을 주되 화면에서 바꿈."""

import math
from dataclasses import asdict, dataclass, field
from datetime import date, timedelta

import pandas as pd
import yfinance as yf
from sqlalchemy import select
from sqlalchemy.orm import Session

from laughtale.data.fundamentals.base import Fundamentals
from laughtale.data.fundamentals.service import get_fundamentals
from laughtale.data.fx import fx_source
from laughtale.data.prices import get_bars
from laughtale.data.providers.yahoo import YahooProvider
from laughtale.db.models import Asset
from laughtale.modules.valuation import dcf as dcfm
from laughtale.modules.valuation import metrics as mm

FINANCIAL_WORDS = ("bank", "financial", "insurance", "capital corp", "bancorp", "은행", "금융", "보험", "증권", "지주")


@dataclass
class Assumptions:
    """None 이면 기본값 (화면에 실제 쓴 값을 돌려줌)."""

    discount_rate: float | None = None  # 요구수익률 (할인율)
    terminal_growth: float | None = None  # 영구성장률
    growth: float | None = None  # 처음 high_years 년 FCF 성장률
    years: int = 10
    high_years: int = 5
    fcf_base: float | None = None  # 기준 FCF (기본: 최근 3년 평균)


@dataclass
class Valuation:
    key: str
    name: str
    currency: str
    source: str
    price: float
    price_date: str
    shares: float
    assumptions: dict
    multiples: dict
    band: dict
    growth: dict
    yearly: list[dict]
    dcf: dict | None
    implied_growth: float | None
    sensitivity: list[dict]
    notes: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def price_currency(key: str) -> str:
    provider, _, symbol = key.partition(":")
    return "KRW" if provider == "krx" else YahooProvider.currency_guess(symbol)


def yahoo_symbol(key: str, f: Fundamentals) -> str:
    provider, _, symbol = key.partition(":")
    if provider == "krx":
        return f.symbol if f.source == "yahoo" else f"{symbol}.KS"
    return symbol


def splits(symbol: str) -> list[tuple[date, float]]:
    try:
        s = yf.Ticker(symbol).splits
    except Exception:  # noqa: BLE001  분할 정보는 보조 (없으면 보정만 생략)
        return []
    return [(pd.Timestamp(d).date(), float(r)) for d, r in s.items() if r and r > 0]


def analyze(db: Session, key: str, a: Assumptions | None = None, today: date | None = None) -> Valuation:
    a = a or Assumptions()
    today = today or date.today()
    f = get_fundamentals(db, key)
    if not f.years:
        raise ValueError("재무 없음")
    provider, _, symbol = key.partition(":")
    first_end = f.years[0].period_end
    bars = get_bars(db, provider, symbol, first_end - timedelta(days=10), today)
    if not bars:
        raise ValueError("주가 없음")
    notes, warnings = list(f.notes), []
    pccy = price_currency(key)
    fx = 1.0  # 재무 통화 → 주가 통화
    if pccy != f.currency:
        if {pccy, f.currency} != {"USD", "KRW"}:
            raise ValueError(f"재무 통화({f.currency})와 주가 통화({pccy})가 달라 계산 불가")
        rate = get_bars(db, *fx_source("USD"), today - timedelta(days=10), today)[-1].close
        fx = rate if f.currency == "USD" else 1 / rate
        notes.append(f"재무 {f.currency} → 주가 {pccy} 현재 환율 {rate:,.1f} 로 환산")
    price, price_date = bars[-1].close, bars[-1].date
    last = f.years[-1]
    shares = f.shares_now or last.shares
    if not shares:
        raise ValueError("주식 수 없음")
    if (today - last.period_end).days > 500:
        warnings.append(f"최근 재무가 {last.fiscal_year} 회계연도 (오래됨)")

    def conv(x: float | None) -> float | None:
        return None if x is None else x * fx

    last_c = mm.AnnualReport(**{**asdict(last), **{k: conv(getattr(last, k)) for k in
                                                  ("revenue", "operating_income", "net_income", "ocf", "capex", "da", "equity",
                                                   "total_debt", "cash", "dividends_paid")}})
    mult = mm.multiples(last_c, price, shares)
    closes = pd.Series({b.date: b.close for b in bars}).sort_index()
    price_at = {}
    for y in f.years:
        s = closes[: y.period_end]
        if len(s) and (y.period_end - s.index[-1]).days <= 10:
            price_at[y.period_end] = float(s.iloc[-1]) / fx  # 재무 통화로
    band = mm.history_band(f, price_at, shares, splits(yahoo_symbol(key, f)))
    growth = mm.growth_summary(f)

    # DCF 가정
    fcfs = [y.fcf for y in f.years[-3:] if y.fcf is not None]
    fcf_base = a.fcf_base if a.fcf_base is not None else (sum(fcfs) / len(fcfs) if fcfs else None)
    kr = pccy == "KRW"
    r = a.discount_rate if a.discount_rate is not None else (0.10 if kr else 0.09)
    tg = a.terminal_growth if a.terminal_growth is not None else (0.02 if kr else 0.025)
    hist_g = growth["revenue_cagr"]
    g = a.growth if a.growth is not None else min(max(hist_g if hist_g is not None else 0.03, 0.0), 0.15)
    assumptions = {"discount_rate": r, "terminal_growth": tg, "growth": g, "years": a.years, "high_years": a.high_years,
                   "fcf_base": fcf_base, "fcf_base_note": "직접 입력" if a.fcf_base is not None else f"최근 {len(fcfs)}년 FCF 평균"}
    net_debt = (last.total_debt or 0.0) - (last.cash or 0.0)
    result, implied, sens = None, None, []
    lower = f.name.lower()
    if any(w in lower for w in FINANCIAL_WORDS):
        warnings.append("금융사는 부채가 영업 자산이라 FCF 할인(DCF)이 맞지 않음. PBR, ROE 로 판단")
    if fcf_base is None or fcf_base <= 0:
        warnings.append("기준 FCF 가 0 이하라 DCF 계산 안 함 (적자 또는 투자 확대기)")
    else:
        try:
            res = dcfm.dcf(fcf_base, dcfm.growth_path(g, tg, a.years, a.high_years), r, tg, net_debt, shares)
        except ValueError as e:
            warnings.append(str(e))
        else:
            per_share = res.per_share * fx
            result = {"per_share": per_share, "margin": per_share / price - 1, "enterprise_value": res.enterprise_value * fx,
                      "equity_value": res.equity_value * fx, "terminal_share": res.pv_terminal_share}
            implied = dcfm.implied_growth(price / fx, fcf_base, r, tg, net_debt, shares, a.years, a.high_years)
            rates = [round(r + d, 4) for d in (-0.02, -0.01, 0, 0.01, 0.02)]
            tgs = [round(tg + d, 4) for d in (-0.01, -0.005, 0, 0.005, 0.01)]
            sens = [{**c, "value": None if c["value"] is None else c["value"] * fx}
                    for c in dcfm.sensitivity(fcf_base, g, rates, tgs, net_debt, shares, a.years, a.high_years)]
            if res.pv_terminal_share > 0.75:
                warnings.append(f"가치의 {res.pv_terminal_share * 100:.0f}% 가 10년 뒤 영구가치 → 가정에 매우 민감")
    return Valuation(
        key=key, name=f.name, currency=pccy, source=f.source, price=price, price_date=price_date.isoformat(), shares=shares,
        assumptions=assumptions, multiples=_clean(asdict(mult)), band=band, growth=growth,
        yearly=[{**row, **{k: conv(row[k]) for k in ("revenue", "net_income", "fcf")}} for row in mm.yearly(f)],
        dcf=result, implied_growth=implied, sensitivity=sens, notes=notes, warnings=warnings,
    )


def _clean(d: dict) -> dict:
    return {k: (None if isinstance(v, float) and (math.isnan(v) or math.isinf(v)) else v) for k, v in d.items()}


def compare(db: Session, keys: list[str]) -> list[dict]:
    """여러 종목 배수, 수익성 비교 (DCF 없이 빠르게)."""
    rows = []
    for k in keys:
        try:
            v = analyze(db, k)
        except Exception as e:  # noqa: BLE001  한 종목 실패가 비교 전체를 막지 않게
            rows.append({"key": k, "name": k, "error": str(e)})
            continue
        m = v.multiples
        last = v.yearly[-1]
        provider, _, symbol = k.partition(":")
        a = db.scalar(select(Asset).where(Asset.provider == provider, Asset.symbol == symbol))  # 등록된 한글 이름 우선
        rows.append({"key": k, "name": a.name if a and a.name and a.name != symbol else v.name, "currency": v.currency, "market_cap": m["market_cap"], "per": m["per"],
                     "pbr": m["pbr"], "ev_ebitda": m["ev_ebitda"], "fcf_yield": m["fcf_yield"], "roe": last["roe"],
                     "op_margin": last["op_margin"], "revenue_cagr": v.growth["revenue_cagr"],
                     "per_median": (v.band["per"] or {}).get("median")})
    return rows
