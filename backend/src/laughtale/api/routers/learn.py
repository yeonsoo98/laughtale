"""배우기, 금리, 거시경제 화면용 API. 계산과 공개 지표는 로그인 없이 (정보 제공 화면)."""

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import pandas as pd
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from laughtale.auth.deps import CurrentUser, SessionDep
from laughtale.core.config import get_settings
from laughtale.data.base import DataProviderError
from laughtale.data.fx import fx_label
from laughtale.data.panel import load_panel, name_of
from laughtale.data.prices import get_bars
from laughtale.data.providers.datagokr import GOLD
from laughtale.data.registry import get_provider
from laughtale.modules.macro.premium import PAIRS, series, summary
from laughtale.modules.tax.engine import load_rules
from laughtale.modules.tax.gold import compare

public = APIRouter(prefix="/public", tags=["learn"])
KST = ZoneInfo("Asia/Seoul")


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


# ---------- 환율 ----------
FX_WINDOWS = (1, 3, 5, 10)


@public.get("/fx/hedge")
def fx_hedge(db: SessionDep, symbol: str = "yahoo:SPY"):
    """미국 대표 ETF 를 달러로 볼 때와 원화로 볼 때 수익률 차이 = 환율 몫. 기간별 실제 시세.
    환헤지(H) 상품은 대략 달러 수익률을 따르고, 두 나라 금리 차만큼 비용이나 이득이 생김 (여기서는 빼고 보여 줌)."""
    if symbol not in ("yahoo:SPY", "yahoo:QQQ"):
        raise HTTPException(422, "SPY, QQQ 만")
    end = date.today()
    start = end - timedelta(days=365 * max(FX_WINDOWS) + 10)
    try:
        usd, _ = load_panel(db, [symbol], start, end, "USD")
        krw, notes = load_panel(db, [symbol], start, end, "KRW")
    except ValueError as e:
        raise HTTPException(503, str(e)) from e
    u, k = usd[symbol].dropna(), krw[symbol].dropna()
    rows = []
    for y in FX_WINDOWS:
        t0 = u.index[-1] - pd.DateOffset(years=y)
        if u.index[0] > t0 + pd.Timedelta(days=7):
            continue
        a, b = u[u.index >= t0], k[k.index >= t0]
        ru, rk = a.iloc[-1] / a.iloc[0] - 1, b.iloc[-1] / b.iloc[0] - 1
        rows.append({"years": y, "from": a.index[0].date().isoformat(), "usd": ru, "krw": rk, "fx": (1 + rk) / (1 + ru) - 1})
    return {"symbol": symbol, "name": name_of(symbol), "asof": u.index[-1].date().isoformat(), "rows": rows,
            "fx_source": fx_label("USD"), "notes": notes}


# ---------- 김치프리미엄 (개인 확인용 출처, 로그인 필요) ----------
router = APIRouter(prefix="/macro", tags=["learn"])


@router.get("/premium")
def kimchi_premium(_: CurrentUser, db: SessionDep, days: int = 365):
    if not get_settings().personal_sources:
        raise HTTPException(404, "이 화면은 공개 배포에서 쓰지 않음 (상업 이용이 안 되는 출처)")
    days = max(30, min(days, 700))
    start, out = date.today() - timedelta(days=days), []
    for pair in PAIRS.values():
        item = {"key": pair.key, "name": pair.name, "when": pair.when, "sources": pair.sources, "rows": [], "summary": None, "unavailable": None}
        try:
            got = [{b.date: b.close for b in get_bars(db, *src, start)} for src in (pair.krw, pair.usd, pair.fx)]
        except (DataProviderError, KeyError) as e:
            item["unavailable"] = "공공데이터포털 키가 있어야 KRX 금 시세를 받음" if pair.key == "GOLD" else f"시세를 받지 못함: {e}"
            out.append(item)
            continue
        # 아직 끝나지 않은 날의 봉은 뺌 (코인 일봉은 다음 날 오전 9시에 끝남, KRX 금은 그날 15:30)
        now = datetime.now(KST)
        done = (now - timedelta(hours=9)).date() - timedelta(days=1) if pair.fx_shift else (now - timedelta(hours=15, minutes=30)).date()
        item["rows"] = [r for r in series(*got, unit_ratio=pair.unit_ratio, fx_shift=pair.fx_shift) if r["date"] <= done.isoformat()]
        item["summary"] = summary(item["rows"])
        if not item["rows"] and pair.key == "GOLD" and not get_provider("datagokr").is_available():
            item["unavailable"] = "공공데이터포털 키가 있어야 KRX 금 시세를 받음"
        out.append(item)
    return {"pairs": out, "note": "개인 확인용. 업비트, Coinbase, Yahoo 시세는 상업 이용 조건이 맞지 않아 공개 서비스 전 교체 예정"}
