"""도메인 공통 타입. 모든 모듈이 이 정의를 공유한다."""

from datetime import date
from enum import StrEnum

from pydantic import BaseModel


class AssetClass(StrEnum):
    EQUITY = "equity"  # 개별 주식
    ETF = "etf"
    CRYPTO = "crypto"
    BOND = "bond"  # 채권, 채권 ETF 는 ETF 로 두고 태그로 구분
    GOLD = "gold"
    COMMODITY = "commodity"  # 원유, 은, 구리 등 (선물, 지수)
    FX = "fx"
    RATE = "rate"  # 금리 지표 (거래 대상 아님, 분석용)
    CASH = "cash"
    FUND = "fund"
    OTHER = "other"


class Market(StrEnum):
    KRX = "KRX"  # 코스피, 코스닥, KRX 금시장
    US = "US"  # NYSE, NASDAQ, AMEX
    UPBIT = "UPBIT"
    GLOBAL = "GLOBAL"  # 선물, 지수, 환율, 금리 등
    OTC = "OTC"  # 장외 채권, 펀드 등 시세 없는 자산


class AccountType(StrEnum):
    GENERAL = "general"  # 일반 위탁
    ISA = "isa"
    IRP = "irp"
    PENSION_SAVINGS = "pension_savings"  # 연금저축
    KRX_GOLD = "krx_gold"  # KRX 금현물 계좌 (증권사 금 전용 계좌, 수량은 g)
    CRYPTO = "crypto"  # 거래소
    OTHER = "other"


class Bar(BaseModel):
    """일봉 한 개."""

    date: date
    open: float
    high: float
    low: float
    close: float
    volume: float = 0.0
    adj_close: float | None = None  # 배당, 분배금 재투자 반영 가격 (백테스트용). 모르면 None


class Instrument(BaseModel):
    """시세를 조회할 수 있는 종목. symbol 은 provider 고유 표기."""

    symbol: str
    name: str = ""
    asset_class: AssetClass
    market: Market
    currency: str  # KRW, USD ...
    provider: str  # 어떤 data provider 로 시세를 받는지
