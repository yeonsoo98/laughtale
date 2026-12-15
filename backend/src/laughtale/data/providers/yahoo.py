"""Yahoo Finance (yfinance). 미국 주식, ETF, 금/원자재 선물(GC=F, CL=F), 환율(KRW=X), 지수.

비공식 엔드포인트라 IP 차단(YFRateLimitError)이 잦음 → DB 캐시를 거쳐서만 호출할 것.
"""

from datetime import date, timedelta

import yfinance as yf

from laughtale.core.types import AssetClass, Bar
from laughtale.data.base import DataProviderError, MarketDataProvider
from laughtale.data.providers._frames import frame_to_bars


class YahooProvider(MarketDataProvider):
    name = "yahoo"
    asset_classes = frozenset({
        AssetClass.EQUITY, AssetClass.ETF, AssetClass.GOLD,
        AssetClass.COMMODITY, AssetClass.FX, AssetClass.BOND,
    })

    def daily_bars(self, symbol: str, start: date, end: date) -> list[Bar]:
        try:
            df = yf.Ticker(symbol).history(
                start=start.isoformat(), end=(end + timedelta(days=1)).isoformat(),
                interval="1d", auto_adjust=False,
            )
        except Exception as e:  # yfinance 는 예외 타입이 자주 바뀜
            raise DataProviderError(f"yahoo {symbol}: {e}") from e
        return frame_to_bars(df)
