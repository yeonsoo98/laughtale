"""가격 표: 여러 종목의 일별 가격(배당 반영 가격이 있으면 그것)을 한 통화로 맞춘 표.

매달 모았다면, 레버리지 비교, 예측 검증이 같이 씀 (모듈끼리 직접 부르지 않도록 data 계층에 둠).
"""

from datetime import date

import pandas as pd
from sqlalchemy.orm import Session

from laughtale.data.base import DataProviderError
from laughtale.data.clean import remove_spikes
from laughtale.data.fx import fx_label, fx_source
from laughtale.data.prices import get_bars, get_total_return
from laughtale.data.providers.yahoo import YahooProvider

# 모의 계산에 쓰는 종목의 화면용 이름
NAMES = {
    "yahoo:SPY": "미국 S&P500 (SPY)", "yahoo:QQQ": "나스닥100 (QQQ)", "yahoo:EFA": "선진국 주식 (EFA)",
    "yahoo:EEM": "신흥국 주식 (EEM)", "yahoo:VNQ": "미국 리츠 (VNQ)", "yahoo:AGG": "미국 종합채권 (AGG)",
    "yahoo:IEF": "미 중기국채 (IEF)", "yahoo:TLT": "미 장기국채 (TLT)", "yahoo:SHY": "미 단기국채 (SHY)",
    "yahoo:BIL": "미 초단기국채 (BIL)", "yahoo:TIP": "미 물가연동채 (TIP)", "yahoo:GLD": "금 (GLD)",
    "yahoo:DBC": "원자재 (DBC)", "krx:069500": "KODEX 200", "krx:360750": "TIGER 미국S&P500",
    "krx:411060": "ACE KRX금현물", "krx:148070": "KOSEF 국고채10년", "upbit:KRW-BTC": "비트코인 (원화)", "yahoo:BTC-USD": "비트코인 (BTC-USD)",
    "yahoo:ETH-USD": "이더리움 (ETH-USD)", "yahoo:AAPL": "애플", "yahoo:MSFT": "마이크로소프트", "yahoo:GOOGL": "알파벳",
    "yahoo:AMZN": "아마존", "yahoo:META": "메타", "yahoo:NVDA": "엔비디아", "yahoo:TSLA": "테슬라", "yahoo:ANT": "앤트로픽", "yahoo:SPCX": "스페이스X", "krx:005930": "삼성전자", "krx:000660": "SK하이닉스", "krx:373220": "LG에너지솔루션",
    "krx:207940": "삼성바이오로직스", "krx:005380": "현대차", "cash": "현금",
}


def to_base_currency(series: dict[str, pd.Series], currencies: dict[str, str], fx: pd.Series | None,
                     base: str = "KRW") -> pd.DataFrame:
    """종목별 가격(현지 통화) → 기준 통화 가격 표. fx: 원/달러 (USDKRW). 날짜는 합집합 후 직전 값 유지."""
    idx = sorted(set().union(*[s.index for s in series.values()]))
    panel = pd.DataFrame(dict(series.items())).reindex(idx).ffill()  # 휴장일은 직전 현지 가격, 환율은 그날 값
    if fx is not None:
        f = fx.reindex(fx.index.union(panel.index)).ffill().reindex(panel.index)
        for k, ccy in currencies.items():
            if base == "KRW" and ccy == "USD":
                panel[k] = panel[k] * f
            elif base == "USD" and ccy == "KRW":
                panel[k] = panel[k] / f
    return panel


KRW_PROVIDERS = {"krx", "upbit", "datagokr", "ecos"}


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
        bars = get_bars(db, *fx_source("USD"), start, end)
        fx, fixed = remove_spikes(pd.Series({pd.Timestamp(b.date): b.close for b in bars}, dtype=float).sort_index())
        notes.append(f"{'원화' if base == 'KRW' else '달러'} 기준: 매일 원/달러 환율로 환산 (환율 효과 포함, {fx_label()})"
                     + (f", 하루만 튄 환율 값 {fixed}개 보정" if fixed else ""))
    if not_adjusted:
        notes.append("배당 재투자 미반영 (가격만): " + ", ".join(not_adjusted))
    return to_base_currency(series, ccy, fx, base), notes
