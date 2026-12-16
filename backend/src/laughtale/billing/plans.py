"""요금제. 가격과 유료 기능 목록은 여기 한 곳에서만 관리.

지금은 LT_ENFORCE_PLANS=false 라 모든 기능이 열려 있음. 무료와 유료 기준은 FEATURES (2026-12-16 확정),
공개할 때 스위치를 켬. 결제 연동은 User.plan, plan_until 을 갱신하는 것으로 붙임.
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
    group: str
    label: str
    detail: str
    pro: bool  # True 면 유료 전용


# 기준 (2026-12-16): 알아보고 계획을 세우는 것은 무료, 매달 지키고 챙기는 것은 유료
FEATURES = (
    Feature("learn", "알아보기", "계좌 기준 한눈에, 연봉별 환급액", "연금저축, IRP, ISA 한도와 조건, 쉬운 설명 9개", False),
    Feature("try", "알아보기", "매달 모았다면", "주식, 채권, 금, 코인을 매달 샀을 때의 과거 결과", False),
    Feature("plan", "정하기", "내 적립 계획", "어느 계좌에 얼마씩 넣을지, 1년에 얼마를 돌려받는지", False),
    Feature("portfolio", "정하기", "계좌, 거래, 내 자산", "여러 증권사 계좌를 원화로 합쳐 보기, 내보내기", False),
    Feature("watch", "정하기", "관심 종목, 기록", "시세 모아 보기, 투자 일지", False),
    Feature("track", "챙기기", "이번 달 넣었는지 확인", "계획 대비 남은 금액, 최근 12달 실천 기록", True),
    Feature("refund", "챙기기", "올해 쌓은 환급액", "지금까지 넣은 돈으로 돌려받을 세금과 12월까지 더 받을 돈", True),
    Feature("tax", "챙기기", "연말 전 절세 점검", "남은 한도, ISA 만기, 해외주식 250만원 공제", True),
    Feature("valuation", "챙기기", "적정주가 확인", "사고 싶은 회사가 평소보다 비싼 편인지", True),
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


def allowed(user: User, key: str) -> bool:
    """화면 일부만 잠글 때. 스위치가 꺼져 있으면 모두 열림."""
    return not (get_settings().enforce_plans and _BY_KEY[key].pro and not is_pro(user))


def requires(key: str) -> Callable:
    """라우터, 경로에 붙이는 이용권 확인. 스위치가 꺼져 있으면 로그인만 확인."""
    feature = _BY_KEY[key]

    def check(user: CurrentUser) -> None:
        if not allowed(user, key):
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
