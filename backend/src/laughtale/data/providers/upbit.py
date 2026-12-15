"""업비트 공개 시세 API (키 불필요). symbol 예: KRW-BTC.

제한: IP 당 그룹별 초당 10회. Origin 헤더를 보내면 10초당 1회로 줄어드므로 서버에서만 호출.
"""

from datetime import date, datetime, timedelta

import httpx

from laughtale.core.types import AssetClass, Bar, Instrument, Market
from laughtale.data.base import DataProviderError, MarketDataProvider

BASE = "https://api.upbit.com/v1"


class UpbitProvider(MarketDataProvider):
    name = "upbit"
    asset_classes = frozenset({AssetClass.CRYPTO})

    def daily_bars(self, symbol: str, start: date, end: date) -> list[Bar]:
        bars: dict[date, Bar] = {}
        cursor = end + timedelta(days=1)
        with httpx.Client(base_url=BASE, timeout=10) as c:
            while cursor > start:
                r = c.get("/candles/days", params={
                    "market": symbol, "count": 200, "to": f"{cursor.isoformat()} 00:00:00",
                })
                if r.status_code != 200:
                    raise DataProviderError(f"upbit {symbol}: HTTP {r.status_code} {r.text[:200]}")
                rows = r.json()
                if not rows:
                    break
                for row in rows:
                    d = datetime.fromisoformat(row["candle_date_time_kst"]).date()
                    if start <= d <= end:
                        bars[d] = Bar(
                            date=d, open=row["opening_price"], high=row["high_price"],
                            low=row["low_price"], close=row["trade_price"],
                            volume=row["candle_acc_trade_volume"],
                        )
                cursor = datetime.fromisoformat(rows[-1]["candle_date_time_kst"]).date()
                if len(rows) < 200:
                    break
        return [bars[d] for d in sorted(bars)]

    def search(self, query: str) -> list[Instrument]:
        r = httpx.get(f"{BASE}/market/all", timeout=10)
        r.raise_for_status()
        q = query.lower()
        return [
            Instrument(
                symbol=m["market"], name=m["korean_name"], asset_class=AssetClass.CRYPTO,
                market=Market.UPBIT, currency=m["market"].split("-")[0], provider=self.name,
            )
            for m in r.json()
            if m["market"].startswith("KRW-")
            and (q in m["market"].lower() or q in m["korean_name"] or q in m["english_name"].lower())
        ][:20]
