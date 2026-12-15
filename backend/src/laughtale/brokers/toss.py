"""토스증권 Open API (2026-08 정식 오픈, 개인 사용 가능).

- REST https://openapi.tossinvest.com , OAuth2 client_credentials
- 국내 + 미국 시세, 계좌/보유, 주문, WebSocket 체결
- 허용 IP 등록 필수 (미등록 IP 는 403) → 개인 데스크탑 공인 IP 를 등록해야 함
- 문서: https://developers.tossinvest.com
TODO(1단계): 실제 키로 토큰 발급, 보유 조회 엔드포인트 확인 후 구현. 요청 한도는 문서 확인 후 설정값으로.
"""

from laughtale.brokers.base import BrokerAdapter, CashBalance, Holding
from laughtale.core.config import get_settings


class TossAdapter(BrokerAdapter):
    name = "toss"

    def is_configured(self) -> bool:
        s = get_settings()
        return bool(s.toss_client_id and s.toss_client_secret)

    def holdings(self) -> list[Holding]:
        raise NotImplementedError("토스 보유 조회: 1단계에서 실제 키로 검증 후 구현")

    def cash(self) -> list[CashBalance]:
        raise NotImplementedError
