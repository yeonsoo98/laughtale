"""미 연준 이사회 데이터 (H.15 국채 금리). 키 없음, 공공 저작물 (출처: Board of Governors of the Federal Reserve System).

FRED 는 약관상 저장, 캐시와 상업 이용이 막혀 있어 같은 금리를 원 공표처에서 받음.
symbol: UST2Y, UST10Y 등 (H.15 국채 만기별 수익률, 일별, 연 %).
"""

import csv
import io
import time
from datetime import date

import httpx

from laughtale.core.types import AssetClass, Bar
from laughtale.data.base import DataProviderError, MarketDataProvider

URL = "https://www.federalreserve.gov/datadownload/Output.aspx"
PACKAGE = "bf17364827e38702b42a58cf8eaa3f78"  # H.15 국채 만기별 수익률 (1개월 ~ 30년, 일별)
SERIES = {
    "UST3M": "RIFLGFCM03_N.B", "UST1Y": "RIFLGFCY01_N.B", "UST2Y": "RIFLGFCY02_N.B", "UST5Y": "RIFLGFCY05_N.B",
    "UST10Y": "RIFLGFCY10_N.B", "UST30Y": "RIFLGFCY30_N.B",
}
NAMES = {"UST3M": "미국 국채 3개월", "UST1Y": "미국 국채 1년", "UST2Y": "미국 국채 2년", "UST5Y": "미국 국채 5년",
         "UST10Y": "미국 국채 10년", "UST30Y": "미국 국채 30년"}


def parse(text: str, column: str) -> list[Bar]:
    rows = list(csv.reader(io.StringIO(text)))
    head = next((i for i, r in enumerate(rows) if r and r[0] == "Time Period"), None)
    if head is None or column not in rows[head]:
        raise DataProviderError("H.15 형식이 바뀜 (Time Period 행 없음)")
    col = rows[head].index(column)
    out = []
    for r in rows[head + 1:]:
        if len(r) <= col or r[col] in ("", "ND", "NC", "NA"):
            continue
        v = float(r[col])
        out.append(Bar(date=date.fromisoformat(r[0]), open=v, high=v, low=v, close=v))
    return out


class FedBoardProvider(MarketDataProvider):
    name = "fedboard"
    asset_classes = frozenset({AssetClass.RATE})

    def daily_bars(self, symbol: str, start: date, end: date) -> list[Bar]:
        if symbol not in SERIES:
            raise DataProviderError(f"fedboard 지원 종목: {', '.join(SERIES)}")
        params = {"rel": "H15", "series": PACKAGE, "from": start.isoformat(), "to": end.isoformat(),
                  "filetype": "csv", "label": "include", "layout": "seriescolumn"}
        r = None
        for attempt in range(4):  # 연준 서버가 가끔 빈 응답(200, 0바이트)을 줌 → 잠깐 쉬고 다시
            try:
                r = httpx.get(URL, params=params, timeout=60, headers={"User-Agent": "Mozilla/5.0"})
            except httpx.HTTPError as e:
                if attempt == 3:
                    raise DataProviderError(f"fedboard {symbol}: {e}") from e
                continue
            if r.status_code == 200 and r.text:
                break
            time.sleep(1.5 * (attempt + 1))
        if r is None or r.status_code != 200 or not r.text:
            raise DataProviderError(f"fedboard {symbol}: 빈 응답 (HTTP {r.status_code if r else '-'})")
        return [b for b in parse(r.text, SERIES[symbol]) if start <= b.date <= end]
