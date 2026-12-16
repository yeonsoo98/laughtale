"""기록: 투자 판단 일지와 저장된 한 장 요약. 에이전트가 읽고 쓰기 쉬운 형태로 노출."""

from datetime import date
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select

from laughtale.api.routers.accounts import visible_asset
from laughtale.auth.deps import CurrentUser, SessionDep
from laughtale.db.models import (
    Account,
    JournalEntry,
    PoneglyphRecord,
    SavingDeposit,
    TaxProfile,
    Transaction,
)
from laughtale.poneglyph import Page

router = APIRouter(prefix="/records", tags=["records"])


class JournalIn(BaseModel):
    entry_date: date
    kind: Literal["decision", "review", "note"] = "note"
    title: str = Field(min_length=1, max_length=200)
    body: str = Field(default="", max_length=20000)
    asset_id: int | None = None
    tags: list[str] = Field(default_factory=list, max_length=20)
    review_date: date | None = None
    author: Literal["user", "agent"] = "user"


class JournalOut(JournalIn):
    id: int
    asset_name: str | None = None


def _out(e: JournalEntry) -> JournalOut:
    return JournalOut(id=e.id, entry_date=e.entry_date, kind=e.kind, title=e.title, body=e.body,
                      asset_id=e.asset_id, tags=e.tags or [], review_date=e.review_date, author=e.author,
                      asset_name=(e.asset.name or e.asset.symbol) if e.asset else None)


def _own(db, user, entry_id: int) -> JournalEntry:
    e = db.get(JournalEntry, entry_id)
    if not e or e.user_id != user.id:
        raise HTTPException(404, "기록 없음")
    return e


@router.get("/journal", response_model=list[JournalOut])
def list_journal(user: CurrentUser, db: SessionDep, due: bool = False, tag: str | None = None):
    """due=true: 다시 볼 날이 오늘 이전인 기록만 (복기 대상)."""
    q = select(JournalEntry).where(JournalEntry.user_id == user.id)
    if due:
        q = q.where(JournalEntry.review_date.is_not(None), JournalEntry.review_date <= date.today())
    rows = [_out(e) for e in db.scalars(q.order_by(JournalEntry.entry_date.desc(), JournalEntry.id.desc()))]
    return [r for r in rows if not tag or tag in r.tags]


@router.post("/journal", response_model=JournalOut, status_code=201)
def create_journal(body: JournalIn, user: CurrentUser, db: SessionDep):
    if body.asset_id:
        visible_asset(db, body.asset_id, user.id)
    e = JournalEntry(user_id=user.id, **body.model_dump())
    db.add(e)
    db.commit()
    return _out(e)


@router.put("/journal/{entry_id}", response_model=JournalOut)
def update_journal(entry_id: int, body: JournalIn, user: CurrentUser, db: SessionDep):
    e = _own(db, user, entry_id)
    if body.asset_id:
        visible_asset(db, body.asset_id, user.id)
    for k, v in body.model_dump().items():
        setattr(e, k, v)
    db.commit()
    return _out(e)


@router.delete("/journal/{entry_id}", status_code=204)
def delete_journal(entry_id: int, user: CurrentUser, db: SessionDep):
    db.delete(_own(db, user, entry_id))
    db.commit()


@router.get("/poneglyph")
def list_pages(user: CurrentUser, db: SessionDep, kind: str | None = None):
    q = select(PoneglyphRecord).where(PoneglyphRecord.user_id == user.id)
    if kind:
        q = q.where(PoneglyphRecord.kind == kind)
    return [{"id": r.id, "kind": r.kind, "title": r.title, "asof": r.asof}
            for r in db.scalars(q.order_by(PoneglyphRecord.asof.desc()))]


@router.get("/poneglyph/{rec_id}", response_model=Page)
def get_page(rec_id: int, user: CurrentUser, db: SessionDep):
    r = db.get(PoneglyphRecord, rec_id)
    if not r or r.user_id != user.id:
        raise HTTPException(404, "요약 없음")
    return Page.model_validate(r.spec)


@router.delete("/poneglyph/{rec_id}", status_code=204)
def delete_page(rec_id: int, user: CurrentUser, db: SessionDep):
    r = db.get(PoneglyphRecord, rec_id)
    if not r or r.user_id != user.id:
        raise HTTPException(404, "요약 없음")
    db.delete(r)
    db.commit()


class PageIn(BaseModel):
    kind: str = Field(default="external", max_length=40)
    page: Page


@router.post("/poneglyph", status_code=201)
def save_page(body: PageIn, user: CurrentUser, db: SessionDep):
    """외부 자료로 만든 한 장 명세 저장 (에이전트가 만든 요약 등)."""
    r = PoneglyphRecord(user_id=user.id, kind=body.kind, title=body.page.title, asof=body.page.asof,
                        spec=body.page.model_dump(mode="json"))
    db.add(r)
    db.commit()
    return {"id": r.id}


@router.get("/export")
def export_all(user: CurrentUser, db: SessionDep):
    """내 기록 전체를 JSON 하나로 (백업, 에이전트 분석용). 비밀번호 등 인증 정보는 제외."""
    accounts = list(db.scalars(select(Account).where(Account.user_id == user.id)))
    txs = list(db.scalars(select(Transaction).where(Transaction.account_id.in_([a.id for a in accounts] or [0]))))
    return {
        "exported_at": date.today().isoformat(),
        "accounts": [{"id": a.id, "name": a.name, "broker": a.broker, "type": a.account_type} for a in accounts],
        "transactions": [{"account_id": t.account_id, "asset": {"provider": t.asset.provider, "symbol": t.asset.symbol,
                          "name": t.asset.name, "class": t.asset.asset_class, "currency": t.asset.currency},
                          "date": t.trade_date.isoformat(), "kind": t.kind, "quantity": t.quantity, "price": t.price,
                          "amount": t.amount, "fee": t.fee, "tax": t.tax, "fx_rate": t.fx_rate, "memo": t.memo} for t in txs],
        "saving_plan": db.scalar(select(TaxProfile.plan).where(TaxProfile.user_id == user.id)),
        "saving_deposits": [{"month": d.month, "bucket": d.bucket, "amount": d.amount}
                            for d in db.scalars(select(SavingDeposit).where(SavingDeposit.user_id == user.id).order_by(SavingDeposit.month))],
        "journal": [_out(e).model_dump(mode="json") for e in db.scalars(select(JournalEntry).where(JournalEntry.user_id == user.id))],
        "poneglyph": [{"kind": r.kind, "asof": r.asof.isoformat(), "spec": r.spec}
                      for r in db.scalars(select(PoneglyphRecord).where(PoneglyphRecord.user_id == user.id))],
    }
