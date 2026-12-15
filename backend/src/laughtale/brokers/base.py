"""증권사, 거래소 계좌 연동 인터페이스. 보유 종목과 현금을 가져와 거래 원장과 대조한다.

증권사마다 adapter 하나. 시세는 data/ provider 담당이고, 여기는 '내 계좌' 정보만 다룬다.
"""

from abc import ABC, abstractmethod

from pydantic import BaseModel


class Holding(BaseModel):
    symbol: str
    name: str = ""
    quantity: float
    avg_price: float
    currency: str
    market: str  # KRX, US ...


class CashBalance(BaseModel):
    currency: str
    amount: float


class BrokerAdapter(ABC):
    name: str

    @abstractmethod
    def is_configured(self) -> bool: ...

    @abstractmethod
    def holdings(self) -> list[Holding]: ...

    @abstractmethod
    def cash(self) -> list[CashBalance]: ...
