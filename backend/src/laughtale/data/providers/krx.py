"""국내 주식, ETF, KRX 금시장 (FinanceDataReader).

2026-09 이후 KRX 가 익명 요청을 막아 일부 기능은 KRX 데이터시스템 무료 계정(LT_KRX_ID/PW) 필요.
"""

import os
from datetime import date

from laughtale.core.config import get_settings
from laughtale.core.types import AssetClass, Bar
from laughtale.data.base import DataProviderError, MarketDataProvider
from laughtale.data.providers._frames import frame_to_bars


class KrxProvider(MarketDataProvider):
    name = "krx"
    asset_classes = frozenset({AssetClass.EQUITY, AssetClass.ETF, AssetClass.GOLD, AssetClass.BOND})

    def __init__(self) -> None:
        s = get_settings()
        if s.krx_id and s.krx_pw:  # FDR, pykrx 가 읽는 환경변수
            os.environ.setdefault("KRX_ID", s.krx_id)
            os.environ.setdefault("KRX_PW", s.krx_pw)

    def daily_bars(self, symbol: str, start: date, end: date) -> list[Bar]:
        import FinanceDataReader as fdr

        try:
            df = fdr.DataReader(symbol, start.isoformat(), end.isoformat())
        except Exception as e:
            raise DataProviderError(f"krx {symbol}: {e}") from e
        return frame_to_bars(df)
