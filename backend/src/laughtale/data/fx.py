"""원화 환율의 기준. 원/달러는 매매기준율(서울외국환중개 고시, 한국은행 ECOS)을 기준으로 하고,
ECOS 키가 없거나 다른 통화면 Yahoo 환율로 대신한다. 화면에는 어느 기준인지 함께 표시.
"""

from laughtale.data.registry import get_provider

ECOS_USDKRW = "731Y001/0000001"
LABELS = {"ecos": "매매기준율 (서울외국환중개 고시, 한국은행 ECOS)", "yahoo": "Yahoo 환율 (매매기준율과 조금 다를 수 있음)"}


def fx_source(currency: str) -> tuple[str, str]:
    """통화 → (provider, symbol). 원/통화 1단위."""
    if currency == "USD" and get_provider("ecos").is_available():
        return "ecos", ECOS_USDKRW
    return "yahoo", f"{currency}KRW=X"


def fx_label(currency: str = "USD") -> str:
    return LABELS[fx_source(currency)[0]]
