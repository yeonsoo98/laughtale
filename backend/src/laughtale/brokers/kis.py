"""한국투자증권 KIS Developers (무료, REST + WebSocket, 국내 + 미국 등 해외, 모의투자 지원).

- 실전 https://openapi.koreainvestment.com:9443 / 모의 https://openapivts.koreainvestment.com:29443
- 토큰 발급 1일 1회 권장 (재발급 제한), 초당 호출 제한 있음 (EGW00201)
- 미국 잔고는 거래소(NASD/NYSE/AMEX)별 조회
TODO(1단계): 모의투자 계좌로 토큰 발급, 국내/해외 잔고 조회 구현.
"""

from laughtale.brokers.base import BrokerAdapter, CashBalance, Holding
from laughtale.core.config import get_settings


class KisAdapter(BrokerAdapter):
    name = "kis"

    def is_configured(self) -> bool:
        s = get_settings()
        return bool(s.kis_app_key and s.kis_app_secret and s.kis_account)

    def holdings(self) -> list[Holding]:
        raise NotImplementedError("KIS 잔고 조회: 1단계에서 모의투자로 검증 후 구현")

    def cash(self) -> list[CashBalance]:
        raise NotImplementedError
