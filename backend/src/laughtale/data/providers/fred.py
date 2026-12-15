"""FRED (미 연준 경제 데이터): 국채 금리, 원자재 지수, 물가 등. symbol 예: DGS10 (미 10년물).

공식 API 는 무료 키(LT_FRED_API_KEY) 필요. 키가 없으면 비활성.
"""

from datetime import date

import httpx

from laughtale.core.config import get_settings
from laughtale.core.types import AssetClass, Bar
from laughtale.data.base import DataProviderError, MarketDataProvider


class FredProvider(MarketDataProvider):
    name = "fred"
    asset_classes = frozenset({AssetClass.RATE, AssetClass.BOND, AssetClass.COMMODITY})
    requires_key = True

    def is_available(self) -> bool:
        return bool(get_settings().fred_api_key)

    def daily_bars(self, symbol: str, start: date, end: date) -> list[Bar]:
        key = get_settings().fred_api_key
        if not key:
            raise DataProviderError("FRED API 키 없음 (LT_FRED_API_KEY)")
        r = httpx.get(
            "https://api.stlouisfed.org/fred/series/observations",
            params={
                "series_id": symbol, "api_key": key, "file_type": "json",
                "observation_start": start.isoformat(), "observation_end": end.isoformat(),
            },
            timeout=15,
        )
        if r.status_code != 200:
            raise DataProviderError(f"fred {symbol}: HTTP {r.status_code}")
        out = []
        for o in r.json().get("observations", []):
            if o["value"] in (".", ""):
                continue
            v = float(o["value"])
            out.append(Bar(date=date.fromisoformat(o["date"]), open=v, high=v, low=v, close=v))
        return out
