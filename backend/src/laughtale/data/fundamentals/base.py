"""재무 표준 형식. 금액은 보고 통화 그대로 (원 단위, 달러 단위), 비어 있으면 None."""

from dataclasses import asdict, dataclass, field
from datetime import date


class FundamentalsError(Exception):
    """재무 데이터를 못 구함 (종목 없음, 키 없음, 형식 다름)."""


@dataclass
class AnnualReport:
    fiscal_year: int
    period_end: date
    revenue: float | None = None
    operating_income: float | None = None
    net_income: float | None = None  # 지배주주 순이익 우선
    ocf: float | None = None  # 영업활동 현금흐름
    capex: float | None = None  # 설비투자 (양수)
    da: float | None = None  # 감가상각비
    equity: float | None = None  # 지배주주 자본
    total_debt: float | None = None  # 차입금, 사채 (리스 제외 가능)
    cash: float | None = None  # 현금성 자산
    shares: float | None = None  # 주식 수 (가중평균 또는 기말)
    dividends_paid: float | None = None  # 배당금 지급 (양수)

    @property
    def fcf(self) -> float | None:
        if self.ocf is None:
            return None
        return self.ocf - (self.capex or 0.0)

    @property
    def eps(self) -> float | None:
        if self.net_income is None or not self.shares:
            return None
        return self.net_income / self.shares


@dataclass
class Fundamentals:
    source: str  # sec, dart, yahoo
    symbol: str
    name: str
    currency: str
    years: list[AnnualReport] = field(default_factory=list)  # 오래된 해부터
    shares_now: float | None = None  # 최신 발행 주식 수 (시가총액 계산용)
    notes: list[str] = field(default_factory=list)

    def to_json(self) -> dict:
        d = asdict(self)
        for y in d["years"]:
            y["period_end"] = y["period_end"].isoformat()
        return d

    @classmethod
    def from_json(cls, d: dict) -> "Fundamentals":
        years = [AnnualReport(**{**y, "period_end": date.fromisoformat(y["period_end"])}) for y in d.get("years", [])]
        return cls(**{**d, "years": years})


def merge_years(rows: dict[date, dict], min_fields: int = 2) -> list[AnnualReport]:
    """기말일별 값 묶음 → 연간 표. 값이 너무 적은 해는 버림."""
    out = []
    for end in sorted(rows):
        vals = {k: v for k, v in rows[end].items() if v is not None}
        if len(vals) < min_fields:
            continue
        fy = end.year if end.month > 3 else end.year - 1  # 1~3월 결산은 직전 연도 회계연도로
        out.append(AnnualReport(fiscal_year=fy, period_end=end, **vals))
    return out
