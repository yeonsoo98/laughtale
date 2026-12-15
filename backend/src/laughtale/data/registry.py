from laughtale.data.base import MarketDataProvider
from laughtale.data.providers.fred import FredProvider
from laughtale.data.providers.krx import KrxProvider
from laughtale.data.providers.upbit import UpbitProvider
from laughtale.data.providers.yahoo import YahooProvider

_PROVIDERS: dict[str, MarketDataProvider] = {
    p.name: p for p in (YahooProvider(), KrxProvider(), UpbitProvider(), FredProvider())
}


def get_provider(name: str) -> MarketDataProvider:
    try:
        return _PROVIDERS[name]
    except KeyError:
        raise KeyError(f"알 수 없는 provider: {name} (가능: {', '.join(_PROVIDERS)})") from None


def list_providers() -> list[MarketDataProvider]:
    return list(_PROVIDERS.values())
