"""요금제. 가격과 유료 기능 목록은 여기 한 곳에서만 관리.

지금은 LT_ENFORCE_PLANS=false 라 모든 기능이 열려 있음. 무료 범위를 확정하면 FEATURES 의 pro 값을
고치고 스위치를 켬. 결제 연동은 User.plan, plan_until 을 갱신하는 것으로 붙임.
"""

from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import UTC, datetime

from fastapi import HTTPException, status

from laughtale.auth.deps import CurrentUser
from laughtale.core.config import get_settings
from laughtale.db.models import User

FREE, PRO = "free", "pro"
PRICE_MONTHLY = 5_900  # 원
PRICE_YEARLY = 59_000


@dataclass(frozen=True)
class Feature:
    key: str
    label: str
    detail: str
    pro: bool  # True 면 유료 전용 (초안, 공개 전 확정)


FEATURES = (
    Feature("portfolio", "내 자산 한 장", "계좌, 거래, 원화 평가, 수익률 추이", False),
    Feature("watch", "관심 종목", "시세, PER, 대략 적정주가 계산", False),
    Feature("journal", "기록", "투자 일지, 한 장 요약 저장, 내보내기", False),
    Feature("tax", "절세", "양도세, 금융소득, ISA, 연금 세액공제", True),
    Feature("backtest", "백테스트", "자산배분 전략, 그때 샀다면", True),
    Feature("valuation", "가치평가", "DCF, 역DCF, 배수 비교, 종목 분석", True),
    Feature("forecast", "예측 검증", "모델과 기준선 비교", True),
)
_BY_KEY = {f.key: f for f in FEATURES}


def is_pro(user: User, now: datetime | None = None) -> bool:
    if user.is_admin:
        return True
    if user.plan != PRO:
        return False
    until = user.plan_until
    if until is None:  # 기한 없음 (직접 부여)
        return True
    if until.tzinfo is None:  # SQLite 는 시간대를 버림, 저장은 항상 UTC
        until = until.replace(tzinfo=UTC)
    return until > (now or datetime.now(UTC))


def requires(key: str) -> Callable:
    """라우터, 경로에 붙이는 이용권 확인. 스위치가 꺼져 있으면 로그인만 확인."""
    feature = _BY_KEY[key]

    def check(user: CurrentUser) -> None:
        if get_settings().enforce_plans and feature.pro and not is_pro(user):
            raise HTTPException(status.HTTP_402_PAYMENT_REQUIRED, f"{feature.label}: 유료 이용권 필요")

    return check


def catalog() -> dict:
    return {
        "currency": "KRW",
        "monthly": PRICE_MONTHLY,
        "yearly": PRICE_YEARLY,
        "enforced": get_settings().enforce_plans,
        "features": [asdict(f) for f in FEATURES],
    }
