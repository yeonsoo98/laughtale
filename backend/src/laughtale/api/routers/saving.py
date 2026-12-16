"""적립 API. 계산 두 가지(적립 계획, 매달 모았다면)와 쉬운 설명용 숫자는 로그인 없이, 저장과 실천 현황은 로그인 후."""

import time
from collections import OrderedDict, defaultdict
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select

from laughtale.auth.deps import CurrentUser, SessionDep
from laughtale.billing.plans import allowed, requires
from laughtale.db.models import Account, SavingDeposit, TaxProfile, Transaction
from laughtale.modules.backtest.service import load_panel
from laughtale.modules.saving.dca import simulate
from laughtale.modules.saving.plan import BUCKETS, Plan, board, build, numbers
from laughtale.modules.saving.progress import progress
from laughtale.modules.tax.report import pension_paid
from laughtale.modules.tax.service import load_deposits

public = APIRouter(prefix="/public", tags=["public"])
router = APIRouter(prefix="/plan", tags=["plan"])

# 초보자가 구분할 수 있는 만큼만. 순서는 화면 순서
OPTIONS = {
    "yahoo:SPY": ("미국 대표기업 500", "주식"), "yahoo:QQQ": ("미국 기술주 100", "주식"), "krx:069500": ("한국 대표기업 200", "주식"),
    "yahoo:IEF": ("미국 국채", "채권"), "yahoo:GLD": ("금", "금"), "yahoo:BTC-USD": ("비트코인", "코인"),
}
MIN_DATE = date(2005, 1, 1)
_HITS: dict[str, list[float]] = defaultdict(list)
MAX_HITS, WINDOW = 60, 600  # 같은 IP 10분에 60번
_CACHE: OrderedDict[tuple, dict] = OrderedDict()
MAX_CACHE = 300


class SavingIn(BaseModel):
    weights: dict[str, float] = Field(min_length=1, max_length=len(OPTIONS))
    monthly: float = Field(default=500_000, ge=10_000, le=100_000_000)
    start: date

    @model_validator(mode="after")
    def _check(self):
        if any(k not in OPTIONS for k in self.weights):
            raise ValueError("목록에 있는 자산만 가능")
        if any(not 0 <= w <= 100 for w in self.weights.values()) or sum(self.weights.values()) <= 0:
            raise ValueError("비율은 0~100, 합은 0보다 크게")
        if not MIN_DATE <= self.start < date.today() - timedelta(days=60):
            raise ValueError("시작은 2005년부터 두 달 전까지")
        return self


@public.get("/saving/options")
def options():
    return [{"key": k, "name": n, "group": g} for k, (n, g) in OPTIONS.items()]


@public.post("/saving")
def saving(body: SavingIn, request: Request, db: SessionDep):
    weights = {k: w for k, w in body.weights.items() if w > 0}
    key = (tuple(sorted(weights.items())), body.monthly, body.start, date.today())
    if key in _CACHE:
        _CACHE.move_to_end(key)
        return _CACHE[key]
    ip, now = request.client.host if request.client else "-", time.time()
    _HITS[ip] = [t for t in _HITS[ip] if now - t < WINDOW]
    if len(_HITS[ip]) >= MAX_HITS:
        raise HTTPException(429, "요청이 많음, 10분 뒤 다시 시도")
    _HITS[ip].append(now)
    try:
        # 어제까지만: 장중 가격이 섞이면 같은 날 결과가 달라짐
        panel, _ = load_panel(db, list(weights), body.start - timedelta(days=10), date.today() - timedelta(days=1), "KRW")
        out = simulate(panel, weights, body.monthly, body.start)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    for a in out["assets"]:
        a["name"], a["group"] = OPTIONS[a["key"]]
    _CACHE[key] = out
    if len(_CACHE) > MAX_CACHE:
        _CACHE.popitem(last=False)
    return out


class PlanIn(BaseModel):
    salary: float = Field(default=0, ge=0, le=10_000_000_000)
    decided_tax: float | None = Field(default=None, ge=0, le=10_000_000_000)
    pension_savings: float = Field(default=0, ge=0, le=100_000_000)
    isa: float = Field(default=0, ge=0, le=100_000_000)
    irp: float = Field(default=0, ge=0, le=100_000_000)
    general: float = Field(default=0, ge=0, le=100_000_000)


@public.post("/plan")
def calculate(body: PlanIn):
    """저장하지 않는 계산. 연봉 등 입력값은 남기지 않음."""
    today = date.today()
    return build(Plan(**body.model_dump()), today.year, today.month)


@public.get("/numbers")
def guide_numbers():
    return numbers(date.today().year)


@public.get("/accounts")
def account_board():
    """연봉 구간별 혜택과 계좌별 기준."""
    return board(date.today().year)


def _profile(db, user_id: int) -> TaxProfile | None:
    return db.scalar(select(TaxProfile).where(TaxProfile.user_id == user_id))


def _pension_paid(db, user_id: int, year: int, deposits: dict) -> tuple[tuple[float, float], bool]:
    """올해 (연금저축, IRP) 납입액과 직접 적은 값인지. 절세 화면과 같은 기준."""
    accounts = db.scalars(select(Account).where(Account.user_id == user_id, Account.account_type.in_(("pension_savings", "irp")))).all()
    txs = db.scalars(select(Transaction).where(Transaction.account_id.in_([a.id for a in accounts]))).all()
    ps, irp = (pension_paid(k, accounts, year, txs, deposits) for k in ("pension_savings", "irp"))
    return (ps[0], irp[0]), ps[2] or irp[2]


@router.get("")
def get_plan(user: CurrentUser, db: SessionDep):
    today = date.today()
    p = _profile(db, user.id)
    saved = p.plan if p else None
    rows = db.execute(
        select(Transaction.trade_date, Account.account_type, Transaction.quantity, Transaction.price, Transaction.fx_rate, Transaction.fee)
        .join(Account, Account.id == Transaction.account_id)
        .where(Account.user_id == user.id, Transaction.kind == "buy", Transaction.trade_date >= date(today.year - 1, today.month, 1),
               Transaction.trade_date <= today)).all()
    buys = [(d, t, (q * price + fee) * fx) for d, t, q, price, fx, fee in rows]
    salary = ((p.years or {}).get(str(today.year)) or {}).get("gross_salary") if p else None
    deposits = load_deposits(db, user.id)
    state = progress(buys, saved, today, deposits)
    result, typed = None, False
    if saved:
        done = {b["key"]: b["done"] for b in state["buckets"]}
        paid, typed = _pension_paid(db, user.id, today.year, deposits)
        result = build(Plan(**saved), today.year, today.month, paid, (done["pension_savings"], done["irp"]))
    locked = not allowed(user, "track")
    if locked:  # 계획은 무료, 실천 확인과 누적 환급은 이용권
        state = progress([], saved, today)
        if result:
            result |= {"paid_year": 0, "refund_now": 0}
    return {"plan": saved, "salary": salary, "result": result, "progress": state, "locked": locked, "paid_typed": typed}


@router.put("")
def put_plan(body: PlanIn, user: CurrentUser, db: SessionDep):
    if not any(getattr(body, k) for k in BUCKETS):
        raise HTTPException(422, "매달 넣을 금액을 한 곳 이상 입력")
    p = _profile(db, user.id)
    if not p:
        p = TaxProfile(user_id=user.id, years={})
        db.add(p)
    p.plan = body.model_dump()
    if body.salary:  # 절세 화면의 총급여와 같은 값을 씀
        y, years = str(date.today().year), dict(p.years or {})
        years[y] = {"salary_only": True, "comprehensive_income": None, **(years.get(y) or {}), "gross_salary": body.salary}
        p.years = years
    db.commit()
    return get_plan(user, db)


class DepositIn(BaseModel):
    month: str = Field(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")
    amounts: dict[str, float]  # 계좌 종류별 금액. 0 이면 표시를 지움

    @model_validator(mode="after")
    def _check(self):
        if not self.amounts or any(k not in BUCKETS for k in self.amounts):
            raise ValueError("계좌 종류 확인 필요")
        if any(not 0 <= v <= 100_000_000 for v in self.amounts.values()):
            raise ValueError("금액은 0원부터 1억원까지")
        t, (y, m) = date.today(), map(int, self.month.split("-"))
        if not 0 <= (t.year - y) * 12 + t.month - m < 12:
            raise ValueError("최근 12달만 표시 가능")
        return self


@router.put("/deposits", dependencies=[Depends(requires("track"))])
def put_deposits(body: DepositIn, user: CurrentUser, db: SessionDep):
    """'넣었음' 표시. 보낸 계좌 종류만 바꾸고 나머지는 그대로."""
    have = {d.bucket: d for d in db.scalars(select(SavingDeposit).where(SavingDeposit.user_id == user.id, SavingDeposit.month == body.month))}
    for k, v in body.amounts.items():
        if v <= 0:
            if k in have:
                db.delete(have[k])
        elif k in have:
            have[k].amount = v
        else:
            db.add(SavingDeposit(user_id=user.id, month=body.month, bucket=k, amount=v))
    db.commit()
    return get_plan(user, db)
