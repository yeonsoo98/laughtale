"""절세 계산. 세율, 한도는 rules/<연도>.yaml 에서 읽는다."""

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import yaml

RULES_DIR = Path(__file__).parent / "rules"


@lru_cache
def load_rules(year: int) -> dict:
    path = RULES_DIR / f"{year}.yaml"
    if not path.exists():
        raise FileNotFoundError(f"{year}년 세법 파일 없음: {path}")
    return yaml.safe_load(path.read_text(encoding="utf-8"))


@dataclass
class PensionCredit:
    eligible_pension_savings: float
    eligible_total: float
    rate: float
    credit: float
    room_left: float  # 한도까지 더 넣을 수 있는 금액
    verified: bool


def pension_tax_credit(pension_savings: float, irp: float, gross_salary: float,
                       year: int = 2026) -> PensionCredit:
    r = load_rules(year)["pension"]
    ps = min(pension_savings, r["pension_savings_limit"])
    total = min(ps + irp, r["combined_limit"])
    rate = (r["credit_rate_low_income"] if gross_salary <= r["income_threshold"]
            else r["credit_rate_high_income"])
    return PensionCredit(
        eligible_pension_savings=ps, eligible_total=total, rate=rate,
        credit=round(total * rate), room_left=max(0.0, r["combined_limit"] - total),
        verified=bool(r.get("verified")),
    )


def overseas_capital_gains_tax(net_gain: float, year: int = 2026) -> float:
    """해외주식 연간 순양도차익(원화) → 양도세."""
    r = load_rules(year)["overseas_stock"]
    return round(max(0.0, net_gain - r["basic_deduction"]) * r["rate"])
