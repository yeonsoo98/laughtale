"""한국은행 ECOS: 국고채 금리, 원/달러 매매기준율 등 공식 통계. 무료 키(LT_ECOS_API_KEY) 필요.

symbol 형식: "통계표코드/항목코드" (일별). 예: 817Y002/010200000 국고채 3년, 817Y002/010210000 국고채 10년,
731Y001/0000001 원/달러 매매기준율. 이용 조건: 한국은행 저작권 보호방침, 공표된 공공데이터는 출처를 밝히고 자유 이용.
"""

from datetime import date

import httpx

from laughtale.core.config import get_settings
from laughtale.core.types import AssetClass, Bar
from laughtale.data.base import DataProviderError, MarketDataProvider

BASE = "https://ecos.bok.or.kr/api/StatisticSearch"
PAGE = 1000
NAMES = {
    "817Y002/010200000": "국고채 3년", "817Y002/010210000": "국고채 10년",
    "731Y001/0000001": "원/달러 매매기준율",
}


class EcosProvider(MarketDataProvider):
    name = "ecos"
    asset_classes = frozenset({AssetClass.RATE, AssetClass.FX})
    requires_key = True

    def is_available(self) -> bool:
        return bool(get_settings().ecos_api_key)

    def daily_bars(self, symbol: str, start: date, end: date) -> list[Bar]:
        key = get_settings().ecos_api_key
        if not key:
            raise DataProviderError("ECOS 키 없음 (LT_ECOS_API_KEY)")
        try:
            stat, item = symbol.split("/", 1)
        except ValueError:
            raise DataProviderError(f"ecos 형식은 통계표/항목: {symbol}") from None
        out: dict[date, Bar] = {}
        first = 1
        with httpx.Client(timeout=20) as c:
            while True:
                url = f"{BASE}/{key}/json/kr/{first}/{first + PAGE - 1}/{stat}/D/{start:%Y%m%d}/{end:%Y%m%d}/{item}"
                r = c.get(url)
                if r.status_code != 200:
                    raise DataProviderError(f"ecos {symbol}: HTTP {r.status_code}")
                body = r.json()
                if "StatisticSearch" not in body:  # 자료 없음(INFO-200) 또는 오류
                    res = body.get("RESULT", {})
                    if res.get("CODE") == "INFO-200":
                        break
                    raise DataProviderError(f"ecos {symbol}: {res.get('CODE')} {res.get('MESSAGE')}")
                rows = body["StatisticSearch"]["row"]
                for row in rows:
                    v = row.get("DATA_VALUE")
                    if v in (None, "", "-"):
                        continue
                    d = date(int(row["TIME"][:4]), int(row["TIME"][4:6]), int(row["TIME"][6:8]))
                    x = float(v)
                    out[d] = Bar(date=d, open=x, high=x, low=x, close=x)
                total = int(body["StatisticSearch"]["list_total_count"])
                first += PAGE
                if first > total:
                    break
        return [out[d] for d in sorted(out)]
