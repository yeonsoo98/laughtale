"""Coinbase Exchange 공개 시세 (키 없음). 김치프리미엄의 해외 가격. symbol 예: BTC-USD.

일봉은 UTC 00:00 시작 = 한국 시각 09:00 시작이라 업비트 일봉과 같은 구간. 한 번에 300개까지.
이용 조건 페이지는 확인하지 못함 (docs/data-sources.md). 개인 용도로만 사용, 공개 전 교체.
"""

from datetime import UTC, date, datetime, timedelta

import httpx

from laughtale.core.types import AssetClass, Bar
from laughtale.data.base import DataProviderError, MarketDataProvider

BASE = "https://api.exchange.coinbase.com"
CHUNK = 290


class CoinbaseProvider(MarketDataProvider):
    name = "coinbase"
    asset_classes = frozenset({AssetClass.CRYPTO})

    def daily_bars(self, symbol: str, start: date, end: date) -> list[Bar]:
        out: dict[date, Bar] = {}
        lo = start
        with httpx.Client(base_url=BASE, timeout=15, headers={"User-Agent": "laughtale"}) as c:
            while lo <= end:
                hi = min(end, lo + timedelta(days=CHUNK))
                r = c.get(f"/products/{symbol}/candles", params={
                    "granularity": 86400,
                    "start": datetime(lo.year, lo.month, lo.day, tzinfo=UTC).isoformat(),
                    "end": datetime(hi.year, hi.month, hi.day, tzinfo=UTC).isoformat(),
                })
                if r.status_code != 200:
                    raise DataProviderError(f"coinbase {symbol}: HTTP {r.status_code} {r.text[:120]}")
                for t, low, high, op, close, vol in r.json():  # [시각, 저가, 고가, 시가, 종가, 거래량]
                    d = datetime.fromtimestamp(t, UTC).date()
                    out[d] = Bar(date=d, open=op, high=high, low=low, close=close, volume=vol)
                lo = hi + timedelta(days=1)
        return [out[d] for d in sorted(out) if start <= d <= end]
