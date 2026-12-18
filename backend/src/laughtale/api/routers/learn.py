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
from laughtale.modules.macro.bond import approx_change, durations
from laughtale.modules.macro.bond import price as bond_price
from laughtale.modules.macro.leverage import drawdown, naive, simulate, zigzag
from laughtale.modules.macro.leverage import load_rules as load_leverage_rules
from laughtale.modules.macro.premium import PAIRS, series, summary
from laughtale.modules.macro.rates import (
    NBER_URL,
    RECESSIONS,
    RECESSIONS_VERIFIED,
    inversions,
    months_to_recession,
    spread,
)
from laughtale.modules.portfolio.allocation import allocation_class
from laughtale.modules.portfolio.valuation import load_portfolio
from laughtale.modules.tax.engine import is_verified, load_rules
from laughtale.modules.tax.gold import compare
from laughtale.modules.tax.irp import Item, mix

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


# ---------- 금리 ----------
RATES = {  # 화면에 쓰는 금리. 키: (provider, symbol, 이름, 출처)
    "UST3M": ("fedboard", "UST3M", "미국 국채 3개월", "연준 H.15"),
    "UST2Y": ("fedboard", "UST2Y", "미국 국채 2년", "연준 H.15"),
    "UST10Y": ("fedboard", "UST10Y", "미국 국채 10년", "연준 H.15"),
    "UST30Y": ("fedboard", "UST30Y", "미국 국채 30년", "연준 H.15"),
    "KTB3Y": ("ecos", "817Y002/010200000", "국고채 3년", "한국은행 ECOS"),
    "KTB10Y": ("ecos", "817Y002/010210000", "국고채 10년", "한국은행 ECOS"),
}


def _thin(points: list[dict], years: int) -> list[dict]:
    """긴 기간은 주 1회 값만 (화면에 충분, 응답 작게)."""
    if years <= 3:
        return points
    out, last = [], None
    for p in points:
        wk = date.fromisoformat(p["date"]).isocalendar()[:2]
        if wk != last:
            out.append(p)
            last = wk
    if points and out[-1] is not points[-1]:
        out.append(points[-1])
    return out


@public.get("/rates")
def rates(db: SessionDep, keys: str = "UST2Y,UST10Y", years: int = 5):
    """일별 금리 (%, 연). 키가 없는 출처(국고채는 ECOS 키)는 unavailable 로."""
    years = max(1, min(years, 50))
    start = date.today() - timedelta(days=365 * years + 7)
    out, missing = [], []
    for k in [x.strip() for x in keys.split(",") if x.strip()][:6]:
        if k not in RATES:
            raise HTTPException(422, f"모르는 금리: {k}")
        prov, sym, name, src = RATES[k]
        if not get_provider(prov).is_available():
            missing.append({"key": k, "name": name, "why": f"{src} 키가 있어야 받음"})
            continue
        try:
            bars = get_bars(db, prov, sym, start)
        except (DataProviderError, KeyError) as e:
            missing.append({"key": k, "name": name, "why": f"받지 못함: {e}"})
            continue
        pts = [{"date": b.date.isoformat(), "value": b.close} for b in bars if b.date >= start]
        out.append({"key": k, "name": name, "source": src, "asof": pts[-1]["date"] if pts else None, "points": _thin(pts, years)})
    return {"series": out, "unavailable": missing}


# ---------- IRP 위험자산 비율 (로그인) ----------
@router.get("/irp-mix")
def irp_mix(user: CurrentUser, db: SessionDep):
    v = load_portfolio(db, user.id)
    items = [Item(name=v.assets[h.asset_id].name or v.assets[h.asset_id].symbol, cls=allocation_class(v.assets[h.asset_id]),
                  currency=v.assets[h.asset_id].currency, value=h.value_krw)
             for h in v.holdings if h.quantity > 0 and v.accounts[h.account_id].account_type == "irp"]
    rules = load_rules(date.today().year)
    return mix(items, rules) | {"checked": is_verified(rules["irp_assets"]), "sources": rules["irp_assets"].get("sources", [])}


# ---------- 채권 ----------
@public.get("/bond/calc")
def bond_calc(coupon: float = 0.03, ytm: float = 0.03, years: float = 10, dy: float = 0.01):
    """채권 값, 듀레이션, 금리가 dy 변할 때 가격 변화 (어림과 정확한 값). 연 2회 이자 (국고채와 같음)."""
    if not (0 <= coupon <= 0.2 and -0.01 <= ytm <= 0.2 and 0.5 <= years <= 50 and -0.05 <= dy <= 0.05):
        raise HTTPException(422, "범위를 벗어남")
    d = durations(coupon, ytm, years)
    after = bond_price(coupon, ytm + dy, years)
    by_years = []
    for y in (1, 3, 5, 10, 20, 30):
        dd = durations(coupon, ytm, y)
        by_years.append({"years": y, "modified": dd["modified"], "change": bond_price(coupon, ytm + dy, y) / dd["price"] - 1})
    return {"price": d["price"], "macaulay": d["macaulay"], "modified": d["modified"], "convexity": d["convexity"],
            "after": after, "exact": after / d["price"] - 1, "approx": approx_change(d["modified"], dy),
            "approx_convex": approx_change(d["modified"], dy, d["convexity"]), "by_years": by_years}


BOND_ETFS = ["yahoo:SHY", "yahoo:IEF", "yahoo:TLT"]


@public.get("/bond/etfs")
def bond_etfs(db: SessionDep):
    """만기가 다른 미국 국채 ETF 세 개의 해마다 수익률 (달러, 배당 다시 투자). 실제 시세."""
    end = date.today()
    try:
        df, notes = load_panel(db, BOND_ETFS, date(end.year - 11, 12, 1), end, "USD")
    except ValueError as e:
        raise HTTPException(503, str(e)) from e
    yearly = df.resample("YE").last()
    rets = yearly.pct_change().dropna(how="all")
    rows = [{"year": int(ix.year), **{k.split(":")[1]: (None if pd.isna(v) else float(v)) for k, v in r.items()}}
            for ix, r in rets.iterrows()]
    return {"names": {k.split(":")[1]: name_of(k) for k in BOND_ETFS}, "rows": rows, "asof": df.index[-1].date().isoformat(),
            "partial_year": end.year, "notes": notes}


@public.get("/rates/spread")
def rates_spread(db: SessionDep, years: int = 50):
    """미국 10년 - 2년 금리차, 역전 구간, 경기침체 기간."""
    years = max(2, min(years, 50))
    start = date.today() - timedelta(days=365 * years + 7)
    try:
        long, short = ({b.date: b.close for b in get_bars(db, "fedboard", k, start)} for k in ("UST10Y", "UST2Y"))
    except (DataProviderError, KeyError) as e:
        raise HTTPException(503, f"금리를 받지 못함: {e}") from e
    pts = [(d, v) for d, v in spread(long, short) if d >= start]
    if not pts:
        raise HTTPException(503, "금리 값 없음")
    inv = [i | {"months_to_recession": months_to_recession(i["start"])} for i in inversions(pts)]
    return {
        "points": _thin([{"date": d.isoformat(), "value": v} for d, v in pts], years),
        "last": {"date": pts[-1][0].isoformat(), "value": pts[-1][1], "long": long[pts[-1][0]], "short": short[pts[-1][0]]},
        "inversions": [{k: (v.isoformat() if isinstance(v, date) else v) for k, v in i.items()} for i in inv],
        "recessions": [{"from": f"{a}-01", "to": f"{b}-28"} for a, b in RECESSIONS],
        "recessions_checked": RECESSIONS_VERIFIED, "recessions_source": NBER_URL, "source": "연준 H.15",
    }


# ---------- 레버리지 ----------
LEV_PERIODS = {  # 실제 역사 구간
    "dotcom": ("2000-03-01", "2003-12-31", "닷컴 붕괴 2000~2003"),
    "gfc": ("2007-10-01", "2010-12-31", "금융위기 2007~2010"),
    "covid": ("2020-01-01", "2021-12-31", "코로나 2020~2021"),
    "hike": ("2021-11-01", "2023-12-31", "금리 인상 2022"),
    "recent": (None, None, "최근 10년"),
}
LEV_FEE = 0.009  # 1년 보수 가정 (미국 3배 나스닥 ETF 수준)


@public.get("/leverage/sim")
def leverage_sim(db: SessionDep, period: str = "recent"):
    """나스닥100 지수 실제 하루 수익률로 2배, 3배를 매일 복리 계산. 빌린 돈 이자는 그날 미국 3개월 국채 금리.
    같은 기간 실제 3배 ETF(TQQQ, 2010-02 상장) 가격도 함께 (계산이 맞는지 비교)."""
    if period not in LEV_PERIODS:
        raise HTTPException(422, f"구간: {', '.join(LEV_PERIODS)}")
    a, b, label = LEV_PERIODS[period]
    end = date.fromisoformat(b) if b else date.today()
    start = date.fromisoformat(a) if a else end - timedelta(days=3652)
    try:
        idx = [x for x in get_bars(db, "yahoo", "^NDX", start - timedelta(days=7), end) if x.date <= end]
        rate = {x.date: x.close / 100 for x in get_bars(db, "fedboard", "UST3M", start - timedelta(days=14), end)}
    except (DataProviderError, KeyError) as e:
        raise HTTPException(503, f"시세를 받지 못함: {e}") from e
    idx = [x for x in idx if x.close > 0]
    first = next((i for i, x in enumerate(idx) if x.date >= start), None)
    if first is None or first == 0 or len(idx) - first < 20:
        raise HTTPException(503, "지수 값이 부족함")
    days = idx[first:]
    rets = [days[i].close / (idx[first + i - 1].close) - 1 for i in range(len(days))]
    last_rate, rs = 0.0, []
    for x in days:
        last_rate = rate.get(x.date, last_rate)
        rs.append(last_rate)
    base = [x.close / idx[first - 1].close for x in days]
    two, three = simulate(rets, 2, LEV_FEE, rs), simulate(rets, 3, LEV_FEE, rs)
    actual = None
    if days[0].date >= date(2010, 3, 1):
        try:
            tq, _ = load_panel(db, ["yahoo:TQQQ"], days[0].date - timedelta(days=7), end, "USD")
            s = tq["yahoo:TQQQ"].dropna()
            s = s[s.index <= pd.Timestamp(end)]
            ref = s[s.index < pd.Timestamp(days[0].date)]
            if len(ref):
                actual = {d.date().isoformat(): float(v / ref.iloc[-1]) for d, v in s[s.index >= pd.Timestamp(days[0].date)].items()}
        except ValueError:
            actual = None
    pts = lambda vals: _thin([{"date": x.date.isoformat(), "value": v} for x, v in zip(days, vals, strict=True)], 4)
    total = base[-1] - 1
    return {
        "period": period, "label": label, "from": days[0].date.isoformat(), "to": days[-1].date.isoformat(), "fee": LEV_FEE,
        "index": pts(base), "x2": pts(two), "x3": pts(three),
        "actual": _thin([{"date": k, "value": v} for k, v in actual.items()], 4) if actual else None,
        "summary": {"index": total, "x2": two[-1] - 1, "x3": three[-1] - 1, "naive3": naive(total, 3),
                    "dd_index": drawdown(base), "dd_x3": drawdown(three),
                    "actual3": (list(actual.values())[-1] - 1) if actual else None},
        "sources": "나스닥100 지수 (Yahoo, 개인 확인용), 미국 3개월 국채 금리 (연준 H.15)",
    }


@public.get("/leverage/rules")
def leverage_rules():
    return load_leverage_rules()


@public.get("/leverage/zigzag")
def leverage_zigzag(days: int = 20, move: float = 0.03, lev: float = 3):
    if not (2 <= days <= 500 and 0 < move <= 0.2 and -3 <= lev <= 3 and lev != 0):
        raise HTTPException(422, "범위를 벗어남")
    return zigzag(days, move, lev)


# ---------- 오늘의 거시경제 ----------
@public.get("/macro/today")
def macro_today(db: SessionDep):
    """오늘 카드 (없으면 만들어 저장). 화면은 KST 날짜 기준."""
    from laughtale.modules.macro.service import make_card
    card = make_card(db, datetime.now(KST).date())
    return card.data | {"comment": card.comment, "comment_model": card.comment_model,
                        "made_at": card.updated_at.isoformat() if card.updated_at else None}
