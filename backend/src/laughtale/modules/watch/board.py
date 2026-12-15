"""관심 종목 표 (네이버 관심 종목 형식) + non-GAAP PER 와 대략 적정주가.

계산 (모든 행의 calc 에 단계별로 남김, 화면의 '계산 보기'):
1. 최근 4분기 EPS 합 (Yahoo Analysis > Earnings History 의 실제 EPS)
2. non-GAAP PER = 현재가 / 4분기 EPS 합 (합이 0 이하면 적자, 계산 안 함)
3. 기준 PER = 사용자가 정한 값, 없으면 지금 PER (지금 받는 배수가 유지된다고 가정)
4. 적정주가 = 기준 PER x 예상 EPS (내년 애널리스트 평균, 없으면 올해)
대략값: 배수와 예상치를 그대로 믿는 계산. 업종, 금리, 성장 둔화는 반영 안 함
"""

from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

from sqlalchemy.orm import Session

from laughtale.data.base import DataProviderError
from laughtale.data.fundamentals import earnings
from laughtale.data.prices import get_bars
from laughtale.modules.watch.multiples import ev_now
from laughtale.modules.watch.quotes import _chg

MANUAL = "manual"


def _price_part(db: Session, provider: str, symbol: str, today: date) -> dict:
    try:
        bars = get_bars(db, provider, symbol, today - timedelta(days=400), today)
    except (DataProviderError, KeyError, ValueError) as e:
        return {"note": f"시세 조회 실패: {e}"}
    if len(bars) < 2:
        return {"note": "시세 없음"}
    last, prev = bars[-1], bars[-2]
    hi = max(b.close for b in bars[-252:])
    return {
        "price": last.close, "date": last.date.isoformat(), "prev": prev.close,
        "change": last.close - prev.close, "change_pct": (last.close / prev.close - 1) * 100 if prev.close else None,
        "open": last.open, "high": last.high, "low": last.low, "volume": last.volume, "value": last.close * last.volume,
        "m1": _chg(bars, 30), "ytd": _chg(bars, since=date(last.date.year, 1, 1)),
        "from_high": (last.close / hi - 1) * 100 if hi else None,
    }


def _prices_parallel(items: list[dict], today: date) -> dict[str, dict]:
    """종목마다 세션을 따로 열어 동시에 (SQLite 쓰기는 prices._store 가 재시도)."""
    from laughtale.db.base import SessionLocal

    def one(it: dict) -> tuple[str, dict]:
        with SessionLocal() as s:
            return f"{it['provider']}:{it['symbol']}", _price_part(s, it["provider"], it["symbol"], today)

    todo = [it for it in items if it["provider"] != MANUAL]
    with ThreadPoolExecutor(max_workers=6) as ex:
        return dict(ex.map(one, todo))


EPS_BASIS = {"+1y": "내년 예상", "0y": "올해 예상", "ttm": "최근 4분기 실적"}


def valuation(price: float | None, data: dict | None, target_per: float | None, basis: str = "+1y") -> dict:
    """EPS 자료 → PER, 적정주가, 계산 단계."""
    out: dict = {"eps_ttm": None, "per": None, "eps_fwd": None, "fair": None, "upside": None, "base_per": None, "calc": None}
    if not data:
        return out
    qs = [q for q in data.get("quarters") or [] if q.get("actual") is not None]
    fwd, fwd_label = earnings.estimate_eps(data, basis)
    calc = {"quarters": qs, "method": sorted({q["method"] for q in qs if q.get("method")}), "eps_fwd_label": fwd_label,
            "analysts": ((data.get("estimate") or {}).get("+1y" if fwd_label == "내년" else "0y") or {}).get("n"),
            "yahoo": data.get("yahoo"), "at": data.get("_at"), "issue": ""}
    out["eps_fwd"], out["calc"] = fwd, calc
    out["market_cap"] = data.get("market_cap")
    if len(qs) < 4:
        calc["issue"] = "분기 실적이 4개 미만이라 PER 계산 안 함" if qs else "EPS 자료 없음 (ETF, 코인, 상장 직후 등)"
        return out
    ttm = sum(q["actual"] for q in qs)
    out["eps_ttm"] = ttm
    if basis == "ttm":
        fwd, fwd_label = ttm, "최근 4분기 실적"
        out["eps_fwd"], calc["eps_fwd_label"], calc["analysts"] = fwd, fwd_label, None
    if price is None:
        return out
    if ttm <= 0:
        calc["issue"] = "최근 4분기 EPS 합이 0 이하 (적자) → PER, 적정주가 계산 안 함"
        return out
    per = price / ttm
    out["per"] = per
    base = target_per if target_per and target_per > 0 else per
    out["base_per"] = base
    calc["base_is_user"] = bool(target_per and target_per > 0)
    if fwd is None:
        calc["issue"] = "애널리스트 예상 EPS 없음 → 적정주가 계산 안 함"
        return out
    if fwd <= 0:
        calc["issue"] = f"{fwd_label} 예상 EPS 가 0 이하 → 적정주가 계산 안 함"
        return out
    out["fair"] = base * fwd
    out["upside"] = (out["fair"] / price - 1) * 100
    return out


def board_rows(db: Session, items: list[dict], refresh: bool = False, today: date | None = None, basis: str = "+1y") -> list[dict]:
    """items: watch 항목 dict (id, provider, symbol, name, currency, target_per, memo)."""
    today = today or date.today()
    need = []
    eps: dict[str, dict | None] = {}
    for it in items:
        if it["provider"] == MANUAL:
            continue
        k = f"{it['provider']}:{it['symbol']}"
        c = earnings.cached(db, it["provider"], it["symbol"])
        eps[k] = c
        if refresh or c is None or not c.get("_fresh") or "ebitda_q" not in c:  # 예전 형식 캐시는 다시 받음
            need.append((it["provider"], it["symbol"]))
    if need:  # 네트워크는 동시에, DB 쓰기는 여기서
        with ThreadPoolExecutor(max_workers=8) as ex:
            got = list(ex.map(lambda ps: earnings.fetch(*ps), need))
        for (p, s), d in zip(need, got, strict=True):
            if d is not None and (d.get("quarters") or d.get("market_cap") or eps.get(f"{p}:{s}") is None):
                earnings.store(db, p, s, d)
        db.commit()
        for p, s in need:
            eps[f"{p}:{s}"] = earnings.cached(db, p, s)
    prices = _prices_parallel(items, today)
    rows = []
    for it in items:
        base = {"id": it["id"], "key": f"{it['provider']}:{it['symbol']}", "provider": it["provider"], "symbol": it["symbol"],
                "name": it["name"], "currency": it["currency"], "memo": it.get("memo", ""), "target_per": it.get("target_per")}
        if it["provider"] == MANUAL:
            rows.append({**base, "note": "비상장, 시세 없음"})
            continue
        price = prices.get(base["key"], {})
        data = eps.get(base["key"])
        ev = ev_now(data, price.get("price")) if data else {}
        rows.append({**base, **price, **valuation(price.get("price"), data, it.get("target_per"), basis),
                     "ev_ebitda": ev.get("multiple"), "sector": (data or {}).get("sector", "")})
    return rows
