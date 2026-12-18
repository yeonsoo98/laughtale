"""Yahoo Finance (yfinance). 미국 주식, ETF, 금/원자재 선물(GC=F, CL=F), 환율(KRW=X), 지수.

비공식 엔드포인트라 IP 차단(YFRateLimitError)이 잦음 → DB 캐시를 거쳐서만 호출할 것.
"""

import logging
import re
from datetime import date, timedelta

import yfinance as yf

from laughtale.core.types import AssetClass, Bar, Instrument, Market
from laughtale.data.base import DataProviderError, MarketDataProvider
from laughtale.data.providers._frames import frame_to_bars

log = logging.getLogger(__name__)
AT_HOUR = re.compile(r"^(.+)@(\d{2})Z$")  # 'GC=F@06Z': 날마다 UTC 06시 가격


class YahooProvider(MarketDataProvider):
    name = "yahoo"
    asset_classes = frozenset({
        AssetClass.EQUITY, AssetClass.ETF, AssetClass.GOLD,
        AssetClass.COMMODITY, AssetClass.FX, AssetClass.BOND,
    })

    def daily_bars(self, symbol: str, start: date, end: date) -> list[Bar]:
        if m := AT_HOUR.match(symbol):
            return self._hour_bars(m[1], int(m[2]), start, end)
        try:
            df = yf.Ticker(symbol).history(
                start=start.isoformat(), end=(end + timedelta(days=1)).isoformat(),
                interval="1d", auto_adjust=False,
            )
        except Exception as e:  # yfinance 는 예외 타입이 자주 바뀜
            raise DataProviderError(f"yahoo {symbol}: {e}") from e
        return frame_to_bars(df)

    def _hour_bars(self, symbol: str, hour_utc: int, start: date, end: date) -> list[Bar]:
        """'GC=F@06Z' 같은 기호: 날마다 UTC 06시 정각 가격 (그 시간 1시간 봉의 시가) 하나를 일봉처럼.
        서로 다른 시장 가격을 같은 시각으로 맞출 때 씀 (김치프리미엄). Yahoo 1시간 봉은 최근 약 2년만 있음."""
        start = max(start, date.today() - timedelta(days=720))
        if start > end:
            return []
        try:
            df = yf.Ticker(symbol).history(start=start.isoformat(), end=(end + timedelta(days=1)).isoformat(),
                                           interval="60m", auto_adjust=False)
        except Exception as e:
            raise DataProviderError(f"yahoo {symbol}@{hour_utc:02d}Z: {e}") from e
        if df is None or df.empty:
            return []
        idx = df.index.tz_convert("UTC") if df.index.tz is not None else df.index.tz_localize("UTC")
        out = []
        for ts, row in zip(idx, df.itertuples(), strict=True):
            if ts.hour == hour_utc and ts.minute == 0:
                px = float(row.Open)
                out.append(Bar(date=ts.date(), open=px, high=px, low=px, close=px, volume=0.0))
        return out

    def search(self, query: str) -> list[Instrument]:
        try:
            quotes = yf.Search(query, max_results=10).quotes
        except Exception as e:
            raise DataProviderError(f"yahoo 검색 실패: {e}") from e
        out = []
        for q in quotes:
            sym, qt = q.get("symbol", ""), q.get("quoteType", "")
            cls = _QUOTE_CLASS.get(qt)
            if not sym or cls is None:
                continue
            if sym in ("GC=F", "MGC=F"):
                cls = AssetClass.GOLD if qt == "FUTURE" else cls
            krx = sym.endswith((".KS", ".KQ"))
            out.append(Instrument(
                symbol=sym, name=q.get("longname") or q.get("shortname") or sym, asset_class=cls,
                market=Market.KRX if krx else Market.GLOBAL if qt in ("FUTURE", "CURRENCY", "INDEX") else Market.US,
                currency=self.currency_guess(sym), provider=self.name,
            ))
        return out

    @staticmethod
    def currency_guess(symbol: str) -> str:
        if symbol.endswith((".KS", ".KQ", "KRW=X")):
            return "KRW"
        if symbol.endswith(".T"):
            return "JPY"
        return "USD"

    def currency(self, symbol: str) -> str:
        """등록 시 정확한 통화 확인. 실패하면 추정값."""
        try:
            c = yf.Ticker(symbol).fast_info.get("currency")
            if c:
                return str(c).upper()
        except Exception as e:  # noqa: BLE001  yfinance 예외 타입이 자주 바뀜
            log.info("yahoo 통화 확인 실패 %s: %s", symbol, e)
        return self.currency_guess(symbol)


_QUOTE_CLASS = {
    "EQUITY": AssetClass.EQUITY, "ETF": AssetClass.ETF, "MUTUALFUND": AssetClass.FUND,
    "FUTURE": AssetClass.COMMODITY, "CURRENCY": AssetClass.FX, "INDEX": AssetClass.OTHER,
    "CRYPTOCURRENCY": AssetClass.CRYPTO,
}
