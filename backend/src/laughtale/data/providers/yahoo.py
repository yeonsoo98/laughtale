"""Yahoo Finance (yfinance). 미국 주식, ETF, 금/원자재 선물(GC=F, CL=F), 환율(KRW=X), 지수.

비공식 엔드포인트라 IP 차단(YFRateLimitError)이 잦음 → DB 캐시를 거쳐서만 호출할 것.
"""

import logging
from datetime import date, timedelta

import yfinance as yf

from laughtale.core.types import AssetClass, Bar, Instrument, Market
from laughtale.data.base import DataProviderError, MarketDataProvider
from laughtale.data.providers._frames import frame_to_bars

log = logging.getLogger(__name__)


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
