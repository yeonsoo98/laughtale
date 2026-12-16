"""DB 에서 절세 점검에 필요한 것을 읽어 report 로 넘김."""

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from laughtale.db.models import Asset, SavingDeposit, TaxProfile, Transaction
from laughtale.modules.portfolio.valuation import load_portfolio
from laughtale.modules.tax.report import Profile, TaxReport, build_report


def load_profile(db: Session, user_id: int, year: int) -> Profile:
    p = db.scalar(select(TaxProfile).where(TaxProfile.user_id == user_id))
    if not p:
        return Profile()
    y = (p.years or {}).get(str(year)) or {}
    return Profile(birth_year=p.birth_year, gross_salary=y.get("gross_salary"),
                   comprehensive_income=y.get("comprehensive_income"), salary_only=y.get("salary_only", True),
                   decided_tax=(p.plan or {}).get("decided_tax") if year == date.today().year else None)


def load_deposits(db: Session, user_id: int) -> dict[tuple[str, str], float]:
    """'넣었음' 표시: {(달, 계좌 종류): 금액}."""
    return {(d.month, d.bucket): d.amount for d in db.scalars(select(SavingDeposit).where(SavingDeposit.user_id == user_id))}


def load_report(db: Session, user_id: int, year: int, today: date | None = None) -> TaxReport:
    view = load_portfolio(db, user_id)
    accounts = view.accounts
    txs = list(db.scalars(select(Transaction).where(Transaction.account_id.in_(accounts or [0]))))
    assets = {a.id: a for a in db.scalars(select(Asset).where(Asset.id.in_({t.asset_id for t in txs} or {0})))}
    return build_report(year, txs, accounts, assets, view.holdings, load_profile(db, user_id, year), today,
                        load_deposits(db, user_id))

