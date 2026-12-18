"""공공데이터포털 금융위원회 시세 (한국거래소 자료, 영업일 다음 날 13시 이후 갱신). 무료 키(LT_DATA_GO_KR_KEY) 필요.

이용 조건: 공공누리 1유형(출처 표시) + 제3자 권리(한국거래소 저작권 표시, 동일조건 변경허락). 화면에 출처 표시.
symbol: 종목 단축코드 또는 종목명 일부. 기본은 "1kg" (금 99.99 1kg 종목, 가격은 1g 단위).
TODO: 키를 받은 뒤 실제 응답의 종목 코드, 종목명 확인 (테스트는 모의 응답으로만 확인함).
"""

from datetime import date, timedelta

import httpx

from laughtale.core.config import get_settings
from laughtale.core.types import AssetClass, Bar
from laughtale.data.base import DataProviderError, MarketDataProvider

GOLD_URL = "https://apis.data.go.kr/1160100/GetGeneralProductInfoService_V3/getGoldPriceInfo"
GOLD = "1kg"
PAGE = 1000


def _match(it: dict, symbol: str) -> bool:
    code = str(it.get("srtnCd", "")).strip()
    name = str(it.get("itmsNm", "")).replace(" ", "").lower()
    return code == symbol or symbol.replace(" ", "").lower() in name


def _num(v) -> float:
    return float(str(v).replace(",", "")) if v not in (None, "") else 0.0


class DataGoKrProvider(MarketDataProvider):
    name = "datagokr"
    asset_classes = frozenset({AssetClass.GOLD})
    requires_key = True

    def is_available(self) -> bool:
        return bool(get_settings().data_go_kr_key)

    def daily_bars(self, symbol: str, start: date, end: date) -> list[Bar]:
        key = get_settings().data_go_kr_key
        if not key:
            raise DataProviderError("공공데이터포털 키 없음 (LT_DATA_GO_KR_KEY)")
        out: dict[date, Bar] = {}
        page = 1
        with httpx.Client(timeout=30) as c:
            while True:
                r = c.get(GOLD_URL, params={
                    "serviceKey": key, "resultType": "json", "numOfRows": PAGE, "pageNo": page,
                    "beginBasDt": f"{start:%Y%m%d}", "endBasDt": f"{end + timedelta(days=1):%Y%m%d}",
                })
                if r.status_code != 200:
                    raise DataProviderError(f"datagokr {symbol}: HTTP {r.status_code} {r.text[:120]}")
                try:
                    body = r.json()["response"]["body"]
                except (ValueError, KeyError) as e:
                    raise DataProviderError(f"datagokr {symbol}: 응답 형식 {r.text[:160]}") from e
                items = (body.get("items") or {}).get("item") or []
                if isinstance(items, dict):
                    items = [items]
                for it in items:
                    if not _match(it, symbol):
                        continue
                    d = date.fromisoformat(f"{it['basDt'][:4]}-{it['basDt'][4:6]}-{it['basDt'][6:8]}")
                    out[d] = Bar(date=d, open=_num(it.get("mkp")), high=_num(it.get("hipr")), low=_num(it.get("lopr")),
                                 close=_num(it.get("clpr")), volume=_num(it.get("trqu")))
                total = int(body.get("totalCount") or 0)
                if page * PAGE >= total:
                    break
                page += 1
        # endBasDt 는 '보다 작은' 조건이라 하루 늘려 불렀음
        return [out[d] for d in sorted(out) if start <= d <= end]
