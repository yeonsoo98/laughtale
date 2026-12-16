"""적립 계획: 매달 넣을 금액을 계좌별로 나눴을 때 돌려받는 세금, 남은 한도, 묶이는 돈.

핵심은 '낼 세금이 있어야 돌려받는다'. 사회초년생은 낼 세금이 적어 연금을 많이 넣어도 환급이 늘지 않는 구간이 있음.
"""

from dataclasses import asdict, dataclass

from laughtale.modules.tax.engine import estimate_tax, load_rules, pension_tax_credit

BUCKETS = ("pension_savings", "isa", "irp", "general")


@dataclass
class Plan:
    salary: float = 0  # 총급여 (연)
    decided_tax: float | None = None  # 결정세액 (원천징수영수증, 지방세 제외). 넣으면 추정 대신 사용
    pension_savings: float = 0  # 이하 월 납입액
    isa: float = 0
    irp: float = 0
    general: float = 0

    @property
    def monthly(self) -> float:
        return self.pension_savings + self.isa + self.irp + self.general


def refund_of(ps: float, irp: float, salary: float, decided: float | None, year: int) -> tuple[float, object, float | None]:
    """연 납입액으로 돌려받는 세금. 낼 세금을 알거나 어림할 수 있으면 그만큼까지만. (환급, 공제 상세, 낼 세금)."""
    c = pension_tax_credit(ps, irp, salary or None, year)
    tax = None
    if decided is not None or salary > 0:
        tax = (decided if decided is not None else estimate_tax(salary, load_rules(year))) * 1.1  # 지방소득세 포함
    return (c.credit if tax is None else min(c.credit, tax)), c, tax


def build(p: Plan, year: int, month: int = 1, paid: tuple[float, float] = (0, 0), paid_now: tuple[float, float] = (0, 0)) -> dict:
    """month: 지금 몇 월. paid: 올해 이미 넣은 (연금저축, IRP), paid_now: 그중 이번 달 몫."""
    rules = load_rules(year)
    pen, isa = rules["pension"], rules["isa"]
    ps_y, irp_y = p.pension_savings * 12, p.irp * 12
    refund, c, tax = refund_of(ps_y, irp_y, p.salary, p.decided_tax, year)
    known = p.decided_tax is not None
    useful = pen["combined_limit"] if tax is None else min(pen["combined_limit"], tax / c.rate)
    # 올해 12월까지 이 계획대로 넣었을 때. 이미 넣은 돈 + 이번 달 남은 몫 + 다음 달부터
    this_year = [done + max(0.0, m - now) + m * (12 - month)
                 for m, done, now in zip((p.pension_savings, p.irp), paid, paid_now, strict=True)]
    refund_now, *_ = refund_of(*paid, p.salary, p.decided_tax, year)
    refund_year, *_ = refund_of(*this_year, p.salary, p.decided_tax, year)
    capped = c.credit > refund + 1000
    won = lambda v: f"{round(v / 10000):,}만원"
    notes = []
    if capped:
        notes.append({"tone": "warn", "text": f"낼 세금이 적어 환급은 연금에 월 {won(useful / 12)}을 넣을 때까지만 늘어남. "
                                              "그보다 넣는 돈은 중간에 꺼낼 수 있는 ISA와 비교해 보기"})
    if ps_y > pen["pension_savings_limit"]:
        notes.append({"tone": "warn", "text": f"연금저축은 월 {won(pen['pension_savings_limit'] / 12)}까지만 세액공제. 넘는 돈은 IRP로 옮기면 공제 대상"})
    if ps_y + irp_y > pen["combined_limit"]:
        notes.append({"tone": "warn", "text": f"연금저축과 IRP를 합쳐 월 {won(pen['combined_limit'] / 12)}까지만 세액공제"})
    if p.isa * 12 > isa["annual_limit"]:
        notes.append({"tone": "warn", "text": f"ISA는 1년에 {won(isa['annual_limit'])}까지 납입. 지난해 남은 한도가 있으면 더 가능"})
    locked = p.pension_savings + p.irp
    if p.monthly and locked / p.monthly > 0.6:
        notes.append({"tone": "info", "text": "매달 넣는 돈의 절반 넘게 55세까지 묶임. 전세, 결혼처럼 곧 쓸 돈은 따로 준비"})
    return {
        "year": year, "input": asdict(p), "monthly": p.monthly, "yearly": p.monthly * 12, "locked": locked,
        "refund": round(refund), "credit": round(c.credit), "rate": c.rate, "capped": capped, "useful_monthly": round(useful / 12),
        "tax": round(tax or 0), "tax_known": known, "tax_checked": rules["salary_tax"]["verified"] == "official",
        "months_left": 13 - month, "paid_year": round(sum(paid)), "refund_now": round(refund_now), "refund_year": round(refund_year),
        "limits": [
            {"key": "pension", "label": "연금 세액공제", "used": c.eligible_total, "limit": pen["combined_limit"]},
            {"key": "isa", "label": "ISA 납입", "used": min(p.isa * 12, isa["annual_limit"]), "limit": isa["annual_limit"]},
        ],
        "isa_low_income": 0 < p.salary <= isa["low_income_salary"],
        "notes": notes,
    }


def numbers(year: int) -> dict:
    """쉬운 설명 화면에 쓰는 세법 숫자. 글에 직접 적지 않고 기준표에서 가져옴."""
    r = load_rules(year)
    pen, isa, sea = r["pension"], r["isa"], r["overseas_stock"]
    return {
        "year": r["year"], "checked": str(r["checked"]),
        "pension_limit": pen["pension_savings_limit"], "combined_limit": pen["combined_limit"], "rate_low": pen["credit_rate_low_income"],
        "rate_high": pen["credit_rate_high_income"], "salary_line": pen["salary_threshold"], "early_rate": pen["non_pension_withdrawal_rate"],
        "isa_year": isa["annual_limit"], "isa_total": isa["total_limit"], "isa_years": isa["min_years"], "isa_free": isa["tax_free_general"],
        "isa_free_low": isa["tax_free_low_income"], "isa_low_salary": isa["low_income_salary"], "isa_rate": isa["separate_tax_rate"],
        "us_free": sea["basic_deduction"], "us_rate": sea["rate"], "interest_rate": r["dividend"]["withholding_rate"],
        "crypto_from": str(r["crypto"]["taxed_from"]),
        "sources": [s for k in ("pension", "isa", "overseas_stock") for s in r[k]["sources"]],
    }


def board(year: int) -> dict:
    """계좌 기준 한눈에: 연봉 구간별 혜택과 계좌별 한도, 꺼내는 조건. 구간 경계는 세법 기준선(서민형 ISA, 연금 공제율)을 포함."""
    r = load_rules(year)
    pen, isa, irp, risky = r["pension"], r["isa"], r["irp"], r["irp_assets"]
    edges = sorted({30_000_000, 40_000_000, isa["low_income_salary"], pen["salary_threshold"], 70_000_000})
    bands = []
    for lo, hi in zip([0, *edges], [*edges, None], strict=True):
        rep = hi - 4_000_000 if not lo else lo + 10_000_000 if hi is None else (lo + hi) / 2
        full = lambda s: refund_of(0, pen["combined_limit"], s, None, year)
        refund, c, tax = full(rep)
        useful = min(pen["combined_limit"], tax / c.rate)
        bands.append({
            "lo": lo, "hi": hi, "salary": rep, "rate": c.rate, "tax": round(tax), "refund": round(refund),
            "refund_lo": round(full(lo + 1)[0]), "refund_hi": round(full(hi or rep * 2)[0]), "useful_monthly": round(useful / 12),
            "isa_free": isa["tax_free_low_income"] if hi and hi <= isa["low_income_salary"] else isa["tax_free_general"],
        })
    level = lambda *keys: all(r[k]["verified"] == "official" for k in keys)
    return {
        "year": r["year"], "checked": str(r["checked"]), "tax_checked": level("salary_tax"), "bands": bands,
        "pension": {"credit_limit": pen["pension_savings_limit"], "combined_limit": pen["combined_limit"], "pay_limit": pen["annual_pay_limit"],
                    "age": pen["receive_age"], "years": pen["receive_years"], "early_rate": pen["non_pension_withdrawal_rate"]},
        "irp": {"reasons": irp["partial_withdrawal"], "risky_limit": risky["risky_limit"], "risky_checked": level("irp_assets")},
        "isa": {"year_limit": isa["annual_limit"], "total_limit": isa["total_limit"], "years": isa["min_years"], "age": isa["min_age"], "rate": isa["separate_tax_rate"]},
        "sources": [{"name": s["name"], "url": s["url"]} for k in ("pension", "irp", "isa", "salary_tax") for s in r[k]["sources"] if s["level"] == "official"],
    }
