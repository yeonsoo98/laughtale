"""DB 테이블. 모든 사용자 데이터는 user_id 로 분리 (나중에 다중 사용자 서비스 대비)."""

from datetime import UTC, date, datetime

from sqlalchemy import (
    JSON,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from laughtale.core.types import AccountType, AssetClass, Market
from laughtale.db.base import Base, TimestampMixin


class User(TimestampMixin, Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    is_admin: Mapped[bool] = mapped_column(default=False)
    is_active: Mapped[bool] = mapped_column(default=True)
    email: Mapped[str | None] = mapped_column(String(254), unique=True, index=True)
    email_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    terms_agreed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # 올리면 모든 기기 로그아웃 (비밀번호 변경, 재설정)
    session_version: Mapped[int] = mapped_column(default=0, server_default="0")
    plan: Mapped[str] = mapped_column(String(10), default="free", server_default="free")
    plan_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # 비우면 기한 없음

    accounts: Mapped[list["Account"]] = relationship(
        back_populates="user", cascade="all, delete-orphan", passive_deletes=True)


class Account(TimestampMixin, Base):
    """증권, 연금, 거래소 계좌. 절세 모듈은 account_type 으로 계산한다."""

    __tablename__ = "accounts"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    broker: Mapped[str] = mapped_column(String(50))  # toss, kis, upbit, manual ...
    account_type: Mapped[AccountType] = mapped_column(String(30))
    base_currency: Mapped[str] = mapped_column(String(3), default="KRW")
    opened_on: Mapped[date | None] = mapped_column(Date)  # ISA 만기, 연금 가입기간 계산
    # 확장 정보: {"isa_variant": "general|low_income", "contributions": {"2026": 6000000}}
    meta: Mapped[dict] = mapped_column(JSON, default=dict)

    user: Mapped[User] = relationship(back_populates="accounts")
    transactions: Mapped[list["Transaction"]] = relationship(
        back_populates="account", cascade="all, delete-orphan", passive_deletes=True)


class Asset(Base):
    """종목 마스터. (provider, symbol) 이 시세 조회 키.

    시세 있는 종목은 모두가 공유 (owner_id 0), 직접 등록한 자산은 그 사용자만 (owner_id = 사용자).
    """

    __tablename__ = "assets"
    __table_args__ = (UniqueConstraint("provider", "symbol", "owner_id", name="uq_assets_provider_symbol_owner"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    symbol: Mapped[str] = mapped_column(String(40))
    name: Mapped[str] = mapped_column(String(200), default="")
    asset_class: Mapped[AssetClass] = mapped_column(String(20))
    market: Mapped[Market] = mapped_column(String(10))
    currency: Mapped[str] = mapped_column(String(3))
    provider: Mapped[str] = mapped_column(String(30))
    owner_id: Mapped[int] = mapped_column(default=0, server_default="0")


class Transaction(TimestampMixin, Base):
    """거래 원장. 보유 현황은 거래를 누적해 계산 (단일 진실 원천)."""

    __tablename__ = "transactions"

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(
        ForeignKey("accounts.id", ondelete="CASCADE"), index=True
    )
    asset_id: Mapped[int] = mapped_column(ForeignKey("assets.id"))
    trade_date: Mapped[date] = mapped_column(Date)
    # buy, sell, dividend, interest(이자, 분배금 외 이자성), price(수동 평가가 갱신, 시세 없는 자산용)
    kind: Mapped[str] = mapped_column(String(20))
    quantity: Mapped[float] = mapped_column(Float, default=0.0)
    price: Mapped[float] = mapped_column(Float, default=0.0)  # 자산 통화 기준 단가
    amount: Mapped[float] = mapped_column(Float, default=0.0)  # 배당 등 총액 (자산 통화)
    fx_rate: Mapped[float] = mapped_column(Float, default=1.0)  # 거래일 환율 (원 / 자산 통화 1단위)
    fee: Mapped[float] = mapped_column(Float, default=0.0)
    tax: Mapped[float] = mapped_column(Float, default=0.0)
    memo: Mapped[str] = mapped_column(String(300), default="")

    account: Mapped[Account] = relationship(back_populates="transactions")
    asset: Mapped[Asset] = relationship()


class PriceBar(Base):
    """일봉 캐시. 외부 API 호출을 줄이고 백테스트 입력으로 쓴다."""

    __tablename__ = "price_bars"
    __table_args__ = (UniqueConstraint("provider", "symbol", "date"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    provider: Mapped[str] = mapped_column(String(30), index=True)
    symbol: Mapped[str] = mapped_column(String(40), index=True)
    date: Mapped[date] = mapped_column(Date)
    open: Mapped[float] = mapped_column(Float)
    high: Mapped[float] = mapped_column(Float)
    low: Mapped[float] = mapped_column(Float)
    close: Mapped[float] = mapped_column(Float)
    volume: Mapped[float] = mapped_column(Float, default=0.0)
    adj_close: Mapped[float | None] = mapped_column(Float)  # 배당 재투자 반영 (yahoo 만 제공)


class FundamentalSnapshot(Base):
    """재무 캐시: 출처별 연간 재무를 통째로 JSON 으로 (형식은 data/fundamentals/base.Fundamentals)."""

    __tablename__ = "fundamental_snapshots"
    __table_args__ = (UniqueConstraint("source", "symbol"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    source: Mapped[str] = mapped_column(String(20))
    symbol: Mapped[str] = mapped_column(String(40), index=True)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC))
    data: Mapped[dict] = mapped_column(JSON)


class JournalEntry(TimestampMixin, Base):
    """기록: 투자 판단 일지. 왜 했는지, 언제 다시 볼지를 구조화해 남긴다 (에이전트가 읽고 씀)."""

    __tablename__ = "journal_entries"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    entry_date: Mapped[date] = mapped_column(Date)
    kind: Mapped[str] = mapped_column(String(20))  # decision, review, note
    title: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(Text, default="")
    asset_id: Mapped[int | None] = mapped_column(ForeignKey("assets.id"))
    tags: Mapped[list] = mapped_column(JSON, default=list)
    review_date: Mapped[date | None] = mapped_column(Date)  # 다시 볼 날
    author: Mapped[str] = mapped_column(String(20), default="user")  # user, agent

    asset: Mapped[Asset | None] = relationship()


class PoneglyphRecord(TimestampMixin, Base):
    """Poneglyph 한 장 명세 저장 (요약도 기록으로 남김). 화면은 명세로 언제든 다시 그림."""

    __tablename__ = "poneglyph_records"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(40))  # portfolio, backtest, external ...
    title: Mapped[str] = mapped_column(String(200))
    asof: Mapped[date] = mapped_column(Date)
    spec: Mapped[dict] = mapped_column(JSON)


class WatchItem(TimestampMixin, Base):
    """관심 종목. 묶음(group_name) 별로 같은 종목을 여러 번 담을 수 있음. 스케줄러가 시세를 미리 받아 둔다."""

    __tablename__ = "watch_items"
    __table_args__ = (UniqueConstraint("user_id", "asset_id", "group_name", name="uq_watch_user_asset_group"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    asset_id: Mapped[int] = mapped_column(ForeignKey("assets.id", ondelete="CASCADE"))
    group_name: Mapped[str] = mapped_column(String(40), default="관심 종목")
    position: Mapped[int] = mapped_column(Integer, default=0)  # 묶음 안 순서 (직접 설정한 순)
    target_per: Mapped[float | None] = mapped_column(Float, nullable=True)  # 적정주가 계산의 기준 PER (없으면 지금 PER)
    memo: Mapped[str] = mapped_column(String(200), default="")
    scenarios: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # {"per": {bear, base, bull}, "ev": {...}} 배수

    asset: Mapped[Asset] = relationship()


class ValuationNote(Base):
    """멀티플 판단 기록: 언제, 어떤 방식으로 몇 배를 줬고 그때 가격, 적정주가, 이유. 나중에 실제 주가와 비교."""

    __tablename__ = "valuation_notes"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    asset_id: Mapped[int] = mapped_column(ForeignKey("assets.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC))
    method: Mapped[str] = mapped_column(String(20))  # per, ev_ebitda
    multiple: Mapped[float] = mapped_column(Float)
    metric: Mapped[float | None] = mapped_column(Float, nullable=True)  # 곱한 값 (EPS 또는 EBITDA)
    metric_label: Mapped[str] = mapped_column(String(40), default="")
    price_at: Mapped[float] = mapped_column(Float)
    fair: Mapped[float] = mapped_column(Float)
    scenarios: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    memo: Mapped[str] = mapped_column(Text, default="")

    asset: Mapped[Asset] = relationship()


class TaxProfile(TimestampMixin, Base):
    """절세 계산용 개인 정보 (사용자당 1개). 연도별로 달라지는 값은 years 에."""

    __tablename__ = "tax_profiles"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    birth_year: Mapped[int | None] = mapped_column()
    # {"2026": {"gross_salary": 60000000, "comprehensive_income": null, "salary_only": true}}
    years: Mapped[dict] = mapped_column(JSON, default=dict)
    # 매달 적립 계획 (원): salary, decided_tax, pension_savings, isa, irp, general
    plan: Mapped[dict | None] = mapped_column(JSON)


class SavingDeposit(TimestampMixin, Base):
    """매달 '넣었음' 표시. 거래를 입력하지 않아도 달마다 계좌 종류별로 넣은 금액을 남김."""

    __tablename__ = "saving_deposits"
    __table_args__ = (UniqueConstraint("user_id", "month", "bucket", name="uq_deposit_user_month_bucket"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    month: Mapped[str] = mapped_column(String(7))  # 2026-12
    bucket: Mapped[str] = mapped_column(String(20))  # pension_savings, isa, irp, general
    amount: Mapped[float] = mapped_column(Float)  # 원


class MacroCard(TimestampMixin, Base):
    """오늘의 거시경제 카드 (하루 한 장, 모든 사용자 공통). data: 지표 값과 출처, comment: AI 한 줄 (키가 없으면 비움)."""

    __tablename__ = "macro_cards"

    id: Mapped[int] = mapped_column(primary_key=True)
    day: Mapped[date] = mapped_column(Date, unique=True)
    data: Mapped[dict] = mapped_column(JSON)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    comment_model: Mapped[str | None] = mapped_column(String(50), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC))  # 다시 만든 시각
