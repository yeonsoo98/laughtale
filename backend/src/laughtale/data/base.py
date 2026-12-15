"""시세 provider 공통 인터페이스. 새 시장, 새 데이터원은 이 클래스를 구현해 registry 에 등록."""

from abc import ABC, abstractmethod
from datetime import date
from typing import ClassVar

from laughtale.core.types import AssetClass, Bar, Instrument


class DataProviderError(RuntimeError):
    pass


class MarketDataProvider(ABC):
    name: str  # registry 키 (yahoo, krx, upbit, fred ...)
    asset_classes: ClassVar[frozenset[AssetClass]]
    requires_key: bool = False

    @abstractmethod
    def daily_bars(self, symbol: str, start: date, end: date) -> list[Bar]:
        """[start, end] 일봉. 오래된 순."""

    def search(self, query: str) -> list[Instrument]:
        """종목 검색. 지원하지 않는 provider 는 빈 목록."""
        return []

    def is_available(self) -> bool:
        """키가 필요한 provider 는 키가 있을 때만 True."""
        return True
