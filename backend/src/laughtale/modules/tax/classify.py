"""종목의 과세 구분 (일반 계좌에 둘 때 기준). 계좌 배치 제안, 양도세, 금융소득 계산이 모두 이걸 씀.

국내 상장 ETF 는 '국내주식형' 만 매매차익 비과세, 나머지(해외, 채권, 원자재, 금, 인버스 등) 는
매매차익도 배당소득 15.4%. 이름 키워드로 판단하므로 틀리면 여기 키워드를 고침.
"""

from enum import StrEnum

from laughtale.core.types import AssetClass
from laughtale.db.models import Asset
from laughtale.modules.portfolio.allocation import allocation_class


class TaxClass(StrEnum):
    FOREIGN_DIRECT = "foreign_direct"      # 해외 상장 주식, ETF 직접 보유: 양도소득 22%, 연 250만 공제
    KR_STOCK = "kr_stock"                  # 국내 상장주식: 소액주주 매매차익 비과세, 배당 15.4%
    KR_EQUITY_ETF = "kr_equity_etf"        # 국내주식형 ETF: 매매차익 비과세, 분배금 15.4%
    KR_OTHER_ETF = "kr_other_etf"          # 그 밖의 국내 상장 ETF: 매매차익, 분배금 모두 배당소득 15.4%
    GOLD_SPOT = "gold_spot"                # KRX 금현물: 매매차익 비과세
    CRYPTO = "crypto"                      # 2029년 과세 시작 예정
    INTEREST = "interest"                  # 예금, 채권 직접 보유 등: 이자 15.4%, 직접 보유 채권 매매차익 비과세
    OTHER = "other"


LABEL = {
    TaxClass.FOREIGN_DIRECT: "해외 직접 투자", TaxClass.KR_STOCK: "국내 주식", TaxClass.KR_EQUITY_ETF: "국내주식형 ETF",
    TaxClass.KR_OTHER_ETF: "국내 상장 기타 ETF", TaxClass.GOLD_SPOT: "금 현물", TaxClass.CRYPTO: "코인",
    TaxClass.INTEREST: "이자형 (예금, 채권)", TaxClass.OTHER: "기타",
}

# 일반 계좌에서 어떻게 과세되는지 한 줄
GENERAL_ACCOUNT_TAX = {
    TaxClass.FOREIGN_DIRECT: "매매차익 22% (연 250만 공제, 손익 통산), 배당 15.4%",
    TaxClass.KR_STOCK: "매매차익 비과세 (대주주 제외), 배당 15.4%",
    TaxClass.KR_EQUITY_ETF: "매매차익 비과세, 분배금 15.4%",
    TaxClass.KR_OTHER_ETF: "매매차익, 분배금 모두 15.4% 배당소득 (금융소득종합과세 합산)",
    TaxClass.GOLD_SPOT: "매매차익 비과세 (실물 인출 시 부가세 10%)",
    TaxClass.CRYPTO: "2028년까지 비과세, 2029년부터 22% (연 250만 공제) 예정",
    TaxClass.INTEREST: "이자 15.4% (금융소득종합과세 합산)",
    TaxClass.OTHER: "확인 필요",
}

_FOREIGN_WORDS = ("미국", "나스닥", "s&p", "다우", "글로벌", "차이나", "중국", "항셍", "일본", "니케이", "인도",
                  "베트남", "유럽", "독일", "선진국", "신흥국", "이머징", "달러", "엔화", "필라델피아", "반도체아시아")
_NOT_DOMESTIC_EQUITY = ("인버스", "채권", "국채", "회사채", "금리", "cd", "kofr", "머니마켓", "원유", "wti", "골드",
                        "금현물", "은선물", "구리", "농산물", "리츠", "부동산", "커버드콜")


def classify(asset: Asset) -> TaxClass:
    cls = AssetClass(asset.asset_class)
    name = (asset.name or "").lower()
    if cls == AssetClass.CRYPTO:
        return TaxClass.CRYPTO
    if asset.provider == "datagokr" and cls == AssetClass.GOLD:
        return TaxClass.GOLD_SPOT  # KRX 금시장 현물
    if asset.provider == "manual":
        if cls == AssetClass.GOLD:
            return TaxClass.GOLD_SPOT  # 수동 금은 KRX 금시장 현물로 가정
        if cls in (AssetClass.CASH, AssetClass.BOND, AssetClass.RATE):
            return TaxClass.INTEREST
        return TaxClass.OTHER
    if asset.provider == "krx":
        if cls in (AssetClass.ETF, AssetClass.FUND, AssetClass.GOLD, AssetClass.BOND, AssetClass.COMMODITY):
            domestic_equity = (allocation_class(asset) == AssetClass.EQUITY
                               and not any(w in name for w in _FOREIGN_WORDS + _NOT_DOMESTIC_EQUITY))
            return TaxClass.KR_EQUITY_ETF if domestic_equity else TaxClass.KR_OTHER_ETF
        return TaxClass.KR_STOCK
    if asset.currency != "KRW" and cls in (AssetClass.EQUITY, AssetClass.ETF, AssetClass.FUND, AssetClass.BOND,
                                           AssetClass.GOLD, AssetClass.COMMODITY):
        return TaxClass.FOREIGN_DIRECT
    return TaxClass.OTHER
