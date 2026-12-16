"""절세 계산의 기본 함수. 세율, 한도는 rules/<연도>.yaml 에서 읽는다 (코드에 숫자 없음)."""

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import yaml

RULES_DIR = Path(__file__).parent / "rules"


@lru_cache
def load_rules(year: int) -> dict:
    """해당 연도 파일, 없으면 그 이전 가장 최근 연도 (meta.fallback_from 에 표시)."""
    years = sorted(int(p.stem) for p in RULES_DIR.glob("*.yaml") if p.stem.isdigit())
    usable = [y for y in years if y <= year]
    if not usable:
        raise FileNotFoundError(f"{year}년 이전 세법 파일 없음")
    picked = usable[-1]
    rules = yaml.safe_load((RULES_DIR / f"{picked}.yaml").read_text(encoding="utf-8"))
    rules["meta"] = {"requested": year, "file_year": picked, "fallback": picked != year}
    return rules


def is_verified(section: dict) -> bool:
    return section.get("verified") in ("official", "secondary", True)


@dataclass
class PensionCredit:
    eligible_pension_savings: float
    eligible_total: float
    rate: float
    credit: float
    room_left: float  # 한도까지 더 넣을 수 있는 금액
    room_pension_savings: float  # 그중 연금저축으로 더 넣을 수 있는 금액
    verified: bool


def pension_rate(r: dict, gross_salary: float | None, comprehensive_income: float | None = None,
                 salary_only: bool = True) -> float:
    """총급여(근로소득만 있으면) 또는 종합소득금액 기준. 모르면 낮은 공제율로 보수적으로."""
    if salary_only and gross_salary is not None:
        low = gross_salary <= r["salary_threshold"]
    elif comprehensive_income is not None:
        low = comprehensive_income <= r["comprehensive_income_threshold"]
    else:
        low = False
    return r["credit_rate_low_income"] if low else r["credit_rate_high_income"]


def pension_tax_credit(pension_savings: float, irp: float, gross_salary: float | None,
                       year: int = 2026, comprehensive_income: float | None = None,
                       salary_only: bool = True) -> PensionCredit:
    r = load_rules(year)["pension"]
    ps = min(pension_savings, r["pension_savings_limit"])
    total = min(ps + irp, r["combined_limit"])
    rate = pension_rate(r, gross_salary, comprehensive_income, salary_only)
    room = max(0.0, r["combined_limit"] - total)
    return PensionCredit(
        eligible_pension_savings=ps, eligible_total=total, rate=rate, credit=round(total * rate),
        room_left=room, room_pension_savings=min(room, max(0.0, r["pension_savings_limit"] - ps)),
        verified=is_verified(r),
    )


def overseas_capital_gains_tax(net_gain: float, year: int = 2026) -> float:
    """해외주식 연간 순양도차익(원화) → 양도세 (지방세 포함)."""
    r = load_rules(year)["overseas_stock"]
    return round(max(0.0, net_gain - r["basic_deduction"]) * r["rate"])


def _bracket(x: float, table: list) -> float:
    """[[상한 또는 null, 율, 기본액, 시작]] → 금액."""
    for upper, rate, base, start in table:
        if upper is None or x <= upper:
            return base + (x - start) * rate
    raise ValueError("구간표 오류")


def estimate_tax(salary: float, rules: dict) -> float:
    """혼자 사는 직장인 기준 결정세액 어림값 (국세). 카드, 보험, 월세 등 다른 공제는 모르므로 실제는 더 적을 수 있음."""
    r = rules["salary_tax"]
    if salary <= 0:
        return 0.0
    earned = salary - min(_bracket(salary, r["deduction"]), r["deduction_limit"])
    pension = min(salary, r["national_pension_monthly_cap"] * 12) * r["national_pension_rate"]
    tax = _bracket(max(0.0, earned - r["basic_deduction"] - pension), r["brackets"])
    credit = _bracket(tax, r["credit"])
    for upper, top, slope, start, floor in r["credit_caps"]:
        if upper is None or salary <= upper:
            credit = min(credit, max(floor, top - (salary - start) * slope))
            break
    return max(0.0, tax - credit - r["standard_credit"])
