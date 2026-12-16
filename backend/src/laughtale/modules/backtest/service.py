"""모의 계산용 가격 표: 배당 반영 가격 수집, 원화 환산. 매달 모았다면, 예측 검증에서 사용."""

from datetime import date

import pandas as pd
from sqlalchemy.orm import Session

from laughtale.data.base import DataProviderError
from laughtale.data.clean import remove_spikes
from laughtale.data.prices import get_bars, get_total_return
from laughtale.data.providers.yahoo import YahooProvider
from laughtale.modules.backtest.portfolio import to_base_currency
from laughtale.modules.backtest.presets import NAMES

KRW_PROVIDERS = {"krx", "upbit"}


def name_of(key: str) -> str:
    return NAMES.get(key, key.split(":", 1)[-1])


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
