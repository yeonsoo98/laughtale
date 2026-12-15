"""'그때 샀다면': 같은 날 같은 금액으로 여러 종목을 각각 샀을 때 지금 얼마인지. 배당 재투자, 원화 기준이면 환율 포함."""

from datetime import date, timedelta

import pandas as pd
from sqlalchemy.orm import Session

from laughtale.modules.backtest.metrics import compute
from laughtale.modules.backtest.service import currency_of, display_names, load_panel


def whatif(db: Session, keys: list[str], buy_date: date, amount: float, base: str = "KRW", today: date | None = None) -> dict:
    today = today or date.today()
    if buy_date >= today:
        raise ValueError("매수일은 오늘 이전")
    panel, notes = load_panel(db, keys, buy_date - timedelta(days=10), today, base)
    local, _ = load_panel(db, keys, buy_date - timedelta(days=10), today, "USD" if base == "KRW" else "KRW")
    names = display_names(db, keys)
    rows, values = [], {}
    for k in keys:
        s = panel[k].dropna()
        s = s[s.index >= pd.Timestamp(buy_date)]
        if len(s) < 2:
            rows.append({"key": k, "name": names[k], "error": f"{buy_date} 이후 가격 없음"})
            continue
        units = amount / s.iloc[0]
        v = s * units
        values[k] = v
        m = compute(s / s.iloc[0])
        ccy = currency_of(k)
        loc = (local[k] if ccy != base else panel[k]).dropna()
        loc = loc[loc.index >= s.index[0]]
        local_ret = float(loc.iloc[-1] / loc.iloc[0] - 1) if len(loc) > 1 else None
        ret = float(s.iloc[-1] / s.iloc[0] - 1)
        rows.append({
            "key": k, "name": names[k], "currency": ccy, "bought": s.index[0].date().isoformat(), "value": float(v.iloc[-1]),
            "return": ret, "local_return": local_ret if ccy != base else None,
            # 환율 효과: 원화 수익 = (1 + 현지 수익) x (1 + 환율 변화) → 환율 변화만
            "fx_effect": ((1 + ret) / (1 + local_ret) - 1) if ccy != base and local_ret is not None else None,
            "cagr": m.cagr, "mdd": m.mdd, "from_peak": float(s.iloc[-1] / s.max() - 1), "years": m.years,
        })
    ok = sorted([r for r in rows if "error" not in r], key=lambda r: -r["return"])
    frame = pd.DataFrame(values).ffill()
    weekly = frame.resample("W-FRI").last().combine_first(frame.tail(1)).dropna(how="all") if len(frame) else frame
    return {"buy_date": buy_date.isoformat(), "amount": amount, "base": base, "rows": ok + [r for r in rows if "error" in r],
            "total_in": amount * len(ok), "total_now": sum(r["value"] for r in ok), "notes": notes,
            "series": [{"date": d.date().isoformat(), **{k: (None if pd.isna(x) else round(float(x), 2)) for k, x in r.items()}}
                       for d, r in weekly.iterrows()]}
