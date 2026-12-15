"""자산 배분 구분: ETF, 펀드는 '무엇을 담았는지'로 본다 (TLT 는 ETF 가 아니라 채권).

종목명, 티커 키워드로 판단. 틀린 경우가 있으면 키워드를 여기에 추가 (한 곳에서만 관리).
"""

from laughtale.core.types import AssetClass
from laughtale.db.models import Asset

LABEL = {
    AssetClass.EQUITY: "주식", AssetClass.CRYPTO: "코인", AssetClass.BOND: "채권", AssetClass.GOLD: "금",
    AssetClass.COMMODITY: "원자재", AssetClass.FX: "외화", AssetClass.CASH: "현금성", AssetClass.RATE: "금리",
    AssetClass.OTHER: "기타",
}

# (분류, 이름 키워드(소문자), 티커)
_RULES: list[tuple[AssetClass, tuple[str, ...], frozenset[str]]] = [
    (AssetClass.CASH, ("cd금리", "머니마켓", "단기자금", "kofr", "sofr", "money market"), frozenset({"BIL", "SGOV", "SHV"})),
    (AssetClass.BOND, ("채권", "국채", "국고채", "회사채", "treasury", "bond", "aggregate"),
     frozenset({"TLT", "SHY", "IEF", "AGG", "BND", "TIP", "LQD", "HYG", "VGLT", "EDV"})),
    (AssetClass.GOLD, ("금현물", "골드", "gold"), frozenset({"GLD", "IAU", "GLDM"})),
    (AssetClass.COMMODITY, ("원유", "wti", "crude", "oil", "원자재", "commodity", "silver", "copper"),
     frozenset({"USO", "DBC", "SLV", "CPER", "PDBC"})),
    (AssetClass.CRYPTO, ("비트코인", "bitcoin", "ethereum", "이더리움"), frozenset({"IBIT", "FBTC", "ETHA"})),
]


def allocation_class(asset: Asset) -> AssetClass:
    cls = AssetClass(asset.asset_class)
    if cls not in (AssetClass.ETF, AssetClass.FUND):
        return cls
    name, sym = (asset.name or "").lower(), asset.symbol.upper().split(".")[0]
    for target, words, tickers in _RULES:
        if sym in tickers or any(w in name for w in words):
            return target
    return AssetClass.EQUITY  # 나머지 ETF 는 주식형으로 봄


def allocation_label(asset: Asset) -> str:
    """표에 보이는 이름. ETF 는 '채권 (ETF)' 처럼 담은 자산과 형태를 함께."""
    base = LABEL[allocation_class(asset)]
    if asset.asset_class in (AssetClass.ETF, AssetClass.FUND):
        return f"{base} ({'ETF' if asset.asset_class == AssetClass.ETF else '펀드'})"
    return base
