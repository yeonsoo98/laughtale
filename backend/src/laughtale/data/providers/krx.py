"""국내 주식, ETF, KRX 금시장 (FinanceDataReader).

2026-09 이후 KRX 가 익명 요청을 막아 일부 기능은 KRX 데이터시스템 무료 계정(LT_KRX_ID/PW) 필요.
"""

import logging
import os
import re
import time
from datetime import date

from laughtale.core.config import get_settings
from laughtale.core.types import AssetClass, Bar, Instrument, Market
from laughtale.data.base import DataProviderError, MarketDataProvider
from laughtale.data.providers._frames import frame_to_bars

log = logging.getLogger(__name__)
_LISTING_TTL = 12 * 3600


def _dart_listing() -> list[Instrument]:
    try:
        import httpx

        from laughtale.data.fundamentals.dart import CORP_CACHE, corp_codes

        if not CORP_CACHE.exists() and not get_settings().dart_api_key:
            return []
        with httpx.Client(timeout=60) as c:
            codes = corp_codes(c)
    except Exception as e:  # noqa: BLE001  보조 목록이라 실패해도 검색은 계속
        log.info("DART 회사 목록 실패: %s", e)
        return []
    return [Instrument(symbol=code, name=name, asset_class=AssetClass.EQUITY, market=Market.KRX, currency="KRW", provider="krx")
            for code, (_, name) in codes.items()]


class KrxProvider(MarketDataProvider):
    name = "krx"
    asset_classes = frozenset({AssetClass.EQUITY, AssetClass.ETF, AssetClass.GOLD, AssetClass.BOND})

    def __init__(self) -> None:
        s = get_settings()
        if s.krx_id and s.krx_pw:  # FDR, pykrx 가 읽는 환경변수
            os.environ.setdefault("KRX_ID", s.krx_id)
            os.environ.setdefault("KRX_PW", s.krx_pw)
        self._listing: list[Instrument] = []
        self._listing_at = 0.0

    def _load_listing(self) -> list[Instrument]:
        """ETF 목록은 익명 가능, 개별 종목 목록은 KRX 로그인이 있을 때만 받아짐."""
        if self._listing and time.time() - self._listing_at < _LISTING_TTL:
            return self._listing
        import FinanceDataReader as fdr

        out: list[Instrument] = []
        for key, cls in (("ETF/KR", AssetClass.ETF), ("KRX", AssetClass.EQUITY)):
            try:
                df = fdr.StockListing(key)
            except Exception as e:  # noqa: BLE001  FDR 예외 타입이 일정하지 않음
                log.info("KRX 목록 %s 실패 (로그인 필요할 수 있음): %s", key, e)
                continue
            code_col = "Symbol" if "Symbol" in df else "Code"
            for code, name in zip(df[code_col], df["Name"], strict=False):
                c = "GOLD" if "금현물" in str(name) else cls
                out.append(Instrument(symbol=str(code), name=str(name),
                                      asset_class=AssetClass.GOLD if c == "GOLD" else cls,
                                      market=Market.KRX, currency="KRW", provider=self.name))
        # 개별 종목 목록이 막혔으면 DART 회사 목록(키가 있을 때 받아 둔 파일)으로 보완
        if not any(i.asset_class == AssetClass.EQUITY for i in out):
            out += _dart_listing()
        if out:
            self._listing, self._listing_at = out, time.time()
        return out

    def search(self, query: str) -> list[Instrument]:
        q = query.strip().lower()
        hits = [i for i in self._load_listing() if q in i.name.lower() or i.symbol == q][:20]
        if not hits and re.fullmatch(r"\d{6}", q):
            # 목록에 없는 6자리 코드: 시세로 존재만 확인 (이름은 등록 시 사용자가 입력)
            hits = [Instrument(symbol=q, name=q, asset_class=AssetClass.EQUITY, market=Market.KRX,
                               currency="KRW", provider=self.name)]
        return hits

    def daily_bars(self, symbol: str, start: date, end: date) -> list[Bar]:
        import FinanceDataReader as fdr

        try:
            df = fdr.DataReader(symbol, start.isoformat(), end.isoformat())
        except Exception as e:
            raise DataProviderError(f"krx {symbol}: {e}") from e
        return frame_to_bars(df)
