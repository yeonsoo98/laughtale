"""백테스트 실행: 가격 수집(배당 반영, 환율) → 시뮬레이션 → 지표, 결과 요약."""

from dataclasses import asdict
from datetime import date, timedelta

import pandas as pd
from sqlalchemy.orm import Session

from laughtale.data.base import DataProviderError
from laughtale.data.clean import remove_spikes
from laughtale.data.prices import get_bars, get_total_return
from laughtale.data.providers.yahoo import YahooProvider
from laughtale.modules.backtest.metrics import compute
from laughtale.modules.backtest.portfolio import first_tradable, simulate, to_base_currency
from laughtale.modules.backtest.presets import NAMES
from laughtale.modules.backtest.strategies import CASH, Fixed, from_spec

KRW_PROVIDERS = {"krx", "upbit"}
MAX_POINTS = 1500


def name_of(key: str) -> str:
    return NAMES.get(key, key.split(":", 1)[-1])


def display_names(db: Session, keys: list[str]) -> dict[str, str]:
    """화면용 이름: 프리셋 이름 → 등록된 종목 이름 → 심볼."""
    from sqlalchemy import select

    from laughtale.db.models import Asset

    out = {}
    for k in keys:
        if k in NAMES:
            out[k] = NAMES[k]
            continue
        provider, _, symbol = k.partition(":")
        a = db.scalar(select(Asset).where(Asset.provider == provider, Asset.symbol == symbol))
        out[k] = a.name if a and a.name and a.name != symbol else symbol
    return out


def currency_of(key: str) -> str:
    provider, symbol = key.split(":", 1)
    return "KRW" if provider in KRW_PROVIDERS else YahooProvider.currency_guess(symbol)


def load_panel(db: Session, keys: list[str], start: date, end: date, base: str) -> tuple[pd.DataFrame, list[str]]:
    notes, series, ccy = [], {}, {}
    not_adjusted = []
    for k in keys:
        provider, symbol = k.split(":", 1)
        try:
            rows, adjusted = get_total_return(db, provider, symbol, start, end)
        except (DataProviderError, KeyError) as e:
            raise ValueError(f"{name_of(k)} 가격 조회 실패: {e}") from e
        if not rows:
            raise ValueError(f"{name_of(k)} 가격 없음")
        s = pd.Series({pd.Timestamp(d): v for d, v in rows}, dtype=float).sort_index()
        series[k], ccy[k] = s, currency_of(k)
        if ccy[k] not in ("KRW", "USD"):
            raise ValueError(f"{name_of(k)}: 원화, 달러 자산만 지원 ({ccy[k]})")
        if not adjusted and provider != "upbit":
            not_adjusted.append(name_of(k))
    fx = None
    if any(c != base for c in ccy.values()):
        bars = get_bars(db, "yahoo", "USDKRW=X", start, end)
        fx, fixed = remove_spikes(pd.Series({pd.Timestamp(b.date): b.close for b in bars}, dtype=float).sort_index())
        notes.append(f"{'원화' if base == 'KRW' else '달러'} 기준: 매일 원/달러 환율로 환산 (환율 효과 포함)"
                     + (f", 하루만 튄 환율 값 {fixed}개 보정" if fixed else ""))
    if not_adjusted:
        notes.append("배당 재투자 미반영 (가격만): " + ", ".join(not_adjusted))
    return to_base_currency(series, ccy, fx, base), notes


def run(db: Session, spec: dict, start: date, end: date | None = None, rebalance: str = "monthly",
        fee_rate: float = 0.001, initial: float = 10_000_000, monthly: float = 0.0, base: str = "KRW",
        benchmark: str | None = None) -> dict:
    end = end or date.today()
    strat = from_spec(spec)
    keys = [k for k in dict.fromkeys(strat.assets() + ([benchmark] if benchmark else [])) if k != CASH]
    fetch_from = start - timedelta(days=strat.lookback_days + 15)
    panel, notes = load_panel(db, keys, fetch_from, end, base)
    strat_cols = [k for k in strat.assets() if k != CASH]
    sim_panel = panel[strat_cols]
    begin = max(pd.Timestamp(start), first_tradable(sim_panel, strat.lookback_days))
    if begin > pd.Timestamp(start) + pd.Timedelta(days=7):
        latest = max(strat_cols, key=lambda c: sim_panel[c].first_valid_index())
        notes.append(f"요청 시작일보다 늦게 시작: {name_of(latest)} 가격이 {sim_panel[latest].first_valid_index().date()} 부터"
                     + (f", 전략 관찰 기간 {strat.lookback_days}일 필요" if strat.lookback_days else ""))
    res = simulate(sim_panel, strat, begin, rebalance, fee_rate, initial, monthly)
    m = compute(res.index)
    out = {
        "start": m.start, "end": m.end, "base": base, "metrics": asdict(m),
        "final_value": res.value.iloc[-1], "contributed": res.contributed.iloc[-1], "fees": res.fees,
        "turnover_per_year": res.turnover_per_year, "rebalances": res.rebalances,
        "last_weights": {name_of(k): v for k, v in sorted(res.last_weights.items(), key=lambda x: -x[1])},
        "targets": [{"date": t.date().isoformat(), "weights": {name_of(k): round(v, 4) for k, v in w.items()}}
                    for t, w in res.targets[-24:]],
        "notes": notes, "benchmark": None,
    }
    frame = pd.DataFrame({"value": res.value, "index": res.index, "contributed": res.contributed})
    frame["drawdown"] = res.index / res.index.cummax() - 1
    if benchmark:
        b = simulate(panel[[benchmark]], Fixed({benchmark: 1.0}), res.index.index[0], "none", fee_rate, initial, monthly)
        b_index = b.index.reindex(frame.index).ffill()
        frame["bench_index"] = b_index
        frame["bench_drawdown"] = b_index / b_index.cummax() - 1
        out["benchmark"] = {"key": benchmark, "name": name_of(benchmark), "metrics": asdict(compute(b.index)),
                            "final_value": b.value.iloc[-1]}
    if len(frame) > MAX_POINTS:  # 화면용으로 주 단위 (마지막 날 유지)
        frame = frame.resample("W").last().combine_first(frame.tail(1)).dropna(how="all")
    out["series"] = [{"date": d.date().isoformat(), **{k: (None if pd.isna(v) else round(float(v), 6)) for k, v in r.items()}}
                     for d, r in frame.iterrows()]
    return out
