"""계좌, 종목, 거래 원장. 모든 조회와 변경은 로그인 사용자의 계좌로 제한."""

import csv
import io
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from typing import Literal

from fastapi import APIRouter, HTTPException, UploadFile
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from laughtale.auth.deps import CurrentUser, SessionDep
from laughtale.core.types import AccountType, AssetClass, Instrument, Market
from laughtale.data.aliases import ALIASES, norm
from laughtale.data.base import DataProviderError
from laughtale.data.registry import get_provider
from laughtale.db.models import Account, Asset, Transaction, User, WatchItem
from laughtale.modules.portfolio.service import build_positions
from laughtale.modules.portfolio.valuation import MANUAL, fx_to_krw
from laughtale.modules.watch import quotes as watch_quotes
from laughtale.modules.watch.groups import GROUPS
from laughtale.modules.watch.quotes import quote_rows

router = APIRouter(tags=["accounts"])
Kind = Literal["buy", "sell", "dividend", "interest", "price"]


# ---------- 종목 ----------
class AssetIn(BaseModel):
    provider: str  # yahoo, krx, upbit, manual
    symbol: str = Field(min_length=1, max_length=40)
    name: str = Field(default="", max_length=200)
    asset_class: AssetClass
    market: Market | None = None
    currency: str | None = Field(default=None, min_length=3, max_length=3)


class AssetOut(BaseModel):
    id: int
    provider: str
    symbol: str
    name: str
    asset_class: str
    market: str
    currency: str


def _asset_out(a: Asset) -> AssetOut:
    return AssetOut(id=a.id, provider=a.provider, symbol=a.symbol, name=a.name,
                    asset_class=a.asset_class, market=a.market, currency=a.currency)


def find_asset(db: Session, provider: str, symbol: str, user_id: int) -> Asset | None:
    """직접 등록한 자산은 본인 것만, 시세 있는 종목은 공용에서."""
    return db.scalar(select(Asset).where(Asset.provider == provider, Asset.symbol == symbol,
                                         Asset.owner_id == (user_id if provider == MANUAL else 0)))


def visible_asset(db: Session, asset_id: int, user_id: int) -> Asset:
    a = db.get(Asset, asset_id)
    if not a or a.owner_id not in (0, user_id):
        raise HTTPException(404, "종목 없음")
    return a


def get_or_create_asset(db: Session, body: AssetIn, user_id: int) -> Asset:
    a = find_asset(db, body.provider, body.symbol, user_id)
    if a:
        if body.name and (not a.name or a.name == a.symbol):
            a.name = body.name
        return a
    if body.provider == MANUAL:
        market, currency = Market.OTC, (body.currency or "KRW").upper()
    else:
        try:
            p = get_provider(body.provider)
        except KeyError as e:
            raise HTTPException(400, str(e)) from e
        market = body.market or {"krx": Market.KRX, "datagokr": Market.KRX, "upbit": Market.UPBIT}.get(body.provider, Market.US)
        currency = body.currency
        if not currency:
            currency = p.currency(body.symbol) if hasattr(p, "currency") else "KRW"
        currency = currency.upper()
    # 공용 종목은 다른 사용자에게도 보이므로, 내장 목록에 있으면 입력한 이름 대신 목록 이름
    known = next((n for prov, sym, n, _, _ in ALIASES if (prov, sym) == (body.provider, body.symbol)), None)
    a = Asset(provider=body.provider, symbol=body.symbol, name=known or body.name or body.symbol,
              asset_class=body.asset_class, market=market, currency=currency,
              owner_id=user_id if body.provider == MANUAL else 0)
    db.add(a)
    db.flush()
    return a


def _rank(nq: str, name: str, symbol: str, extra: tuple[str, ...] = ()) -> int | None:
    """0 이름이나 코드가 정확히 같음, 1 그것으로 시작, 2 포함, None 무관."""
    keys = [norm(name), symbol.lower(), *(norm(e) for e in extra)]
    if nq in keys:
        return 0
    if any(k.startswith(nq) for k in keys):
        return 1
    if any(nq in k for k in keys):
        return 2
    return None


KRW_ALIAS = {"krx", "datagokr"}  # 내장 목록 중 원화 종목의 출처


def local_hits(db: Session, q: str, provider: str | None = None) -> list[tuple[int, Instrument]]:
    """내장 한글 목록과 등록된 종목 (DB 만, 빠름)."""
    nq = norm(q)
    out: list[tuple[int, Instrument]] = []
    for prov, sym, name, cls, extra in ALIASES:
        if provider and prov != provider:
            continue
        r = _rank(nq, name, sym, extra)
        if r is not None:
            out.append((r, Instrument(symbol=sym, name=name, asset_class=cls, market=Market.KRX if prov in KRW_ALIAS else Market.US,
                                      currency="KRW" if prov in KRW_ALIAS else "USD", provider=prov)))
    for a in db.scalars(select(Asset).where(Asset.provider != MANUAL)):
        if provider and a.provider != provider:
            continue
        r = _rank(nq, a.name, a.symbol)
        if r is not None:
            out.append((r, Instrument(symbol=a.symbol, name=a.name, asset_class=a.asset_class, market=a.market,
                                      currency=a.currency, provider=a.provider)))
    return out


def remote_hits(q: str, provider: str | None = None) -> list[tuple[int, Instrument]]:
    """krx, upbit, yahoo 동시에 (DB 안 씀, 하나가 실패해도 나머지)."""
    names = [provider] if provider else ["krx", "upbit", "yahoo"]

    def one(n: str) -> list[Instrument]:
        try:
            return get_provider(n).search(q)
        except DataProviderError:
            return []

    with ThreadPoolExecutor(max_workers=3) as ex:
        remote = list(ex.map(one, names))
    nq = norm(q)
    out = []
    for hits in remote:
        for i in hits:
            r = _rank(nq, i.name, i.symbol)
            out.append((r if r is not None else 3, i))
    return out


def merge_hits(hits: list[tuple[int, Instrument]], limit: int = 30) -> list[Instrument]:
    seen, result = set(), []
    for _, i in sorted(hits, key=lambda x: x[0]):  # 안정 정렬: 같은 순위면 내장 목록, 등록 종목이 먼저
        k = (i.provider, i.symbol)
        if k not in seen:
            seen.add(k)
            result.append(i)
    return result[:limit]


@router.get("/assets/search", response_model=list[Instrument])
def search_assets(_: CurrentUser, db: SessionDep, q: str, provider: str | None = None):
    """한 칸 검색: 내장 한글 이름 목록과 등록된 종목을 먼저, 그다음 krx, upbit, yahoo.

    순서: 이름이나 코드가 정확히 같은 것 → 이름으로 시작 → 포함.
    """
    q = q.strip()
    if not q:
        return []
    try:
        return merge_hits(local_hits(db, q, provider) + remote_hits(q, provider))
    except KeyError as e:
        raise HTTPException(404, str(e)) from e


@router.post("/assets", response_model=AssetOut)
def register_asset(body: AssetIn, user: CurrentUser, db: SessionDep):
    a = get_or_create_asset(db, body, user.id)
    if a.provider == MANUAL and body.currency and a.currency != body.currency.upper():
        raise HTTPException(409, f"'{a.name}' 은 이미 {a.currency} 자산으로 등록됨, 다른 이름으로 등록")
    db.commit()
    return _asset_out(a)


# ---------- 계좌 ----------
class AccountMeta(BaseModel):
    """절세 계산용 계좌 정보. contributions: 연도별 납입액 (원), 예: {"2026": 6000000}."""

    isa_variant: Literal["general", "low_income"] | None = None  # ISA 일반형, 서민형(농어민형 포함)
    contributions: dict[str, float] = Field(default_factory=dict)

    @field_validator("contributions")
    @classmethod
    def _years(cls, v: dict[str, float]) -> dict[str, float]:
        for y, amt in v.items():
            if not (y.isdigit() and 2000 <= int(y) <= 2100) or amt < 0:
                raise ValueError("납입액은 {연도: 0 이상 금액}")
        return v


class AccountIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    broker: str = Field(default="manual", max_length=50)
    account_type: AccountType
    base_currency: str = "KRW"
    opened_on: date | None = None
    meta: AccountMeta = Field(default_factory=AccountMeta)


class AccountPatch(BaseModel):
    """보낸 항목만 바꿈 (이름만 고쳐도 납입 정보가 지워지지 않게)."""

    name: str | None = Field(default=None, min_length=1, max_length=100)
    broker: str | None = Field(default=None, max_length=50)
    account_type: AccountType | None = None
    base_currency: str | None = None
    opened_on: date | None = None
    meta: AccountMeta | None = None


class AccountOut(AccountIn):
    id: int


def _account_out(a: Account) -> AccountOut:
    return AccountOut(id=a.id, name=a.name, broker=a.broker, account_type=a.account_type,
                      base_currency=a.base_currency, opened_on=a.opened_on,
                      meta=AccountMeta.model_validate(a.meta or {}))


def _own_account(db: Session, user: User, account_id: int) -> Account:
    a = db.get(Account, account_id)
    if not a or a.user_id != user.id:
        raise HTTPException(404, "계좌 없음")
    return a


def _name_taken(db: Session, user: User, name: str, exclude: int | None = None) -> bool:
    q = select(Account).where(Account.user_id == user.id, Account.name == name)
    if exclude:
        q = q.where(Account.id != exclude)
    return db.scalar(q) is not None


@router.get("/accounts", response_model=list[AccountOut])
def list_accounts(user: CurrentUser, db: SessionDep):
    return [_account_out(a) for a in db.scalars(select(Account).where(Account.user_id == user.id).order_by(Account.id))]


@router.post("/accounts", response_model=AccountOut, status_code=201)
def create_account(body: AccountIn, user: CurrentUser, db: SessionDep):
    if _name_taken(db, user, body.name):
        raise HTTPException(409, "같은 이름의 계좌 있음")
    a = Account(user_id=user.id, **body.model_dump(exclude={"meta"}), meta=body.meta.model_dump(exclude_none=True))
    db.add(a)
    db.commit()
    return _account_out(a)


@router.patch("/accounts/{account_id}", response_model=AccountOut)
def update_account(account_id: int, body: AccountPatch, user: CurrentUser, db: SessionDep):
    a = _own_account(db, user, account_id)
    data = body.model_dump(exclude_unset=True)
    if data.get("name") and _name_taken(db, user, data["name"], exclude=a.id):
        raise HTTPException(409, "같은 이름의 계좌 있음")
    if "meta" in data:
        a.meta = body.meta.model_dump(exclude_none=True) if body.meta else {}
        data.pop("meta")
    for k, v in data.items():
        if v is not None or k == "opened_on":
            setattr(a, k, v)
    db.commit()
    return _account_out(a)


@router.delete("/accounts/{account_id}", status_code=204)
def delete_account(account_id: int, user: CurrentUser, db: SessionDep):
    a = _own_account(db, user, account_id)
    for t in db.scalars(select(Transaction).where(Transaction.account_id == a.id)):
        db.delete(t)
    db.delete(a)
    db.commit()


# ---------- 거래 ----------
class TxIn(BaseModel):
    account_id: int
    asset_id: int
    trade_date: date
    kind: Kind
    quantity: float = Field(default=0.0, ge=0)
    price: float = Field(default=0.0, ge=0)
    amount: float = Field(default=0.0, ge=0)
    fee: float = Field(default=0.0, ge=0)
    tax: float = Field(default=0.0, ge=0)
    fx_rate: float | None = Field(default=None, gt=0)  # 비우면 거래일 환율 자동
    memo: str = Field(default="", max_length=300)


class TxOut(BaseModel):
    id: int
    account_id: int
    account: str
    asset: AssetOut
    trade_date: date
    kind: str
    quantity: float
    price: float
    amount: float
    fee: float
    tax: float
    fx_rate: float
    memo: str


def _tx_out(t: Transaction) -> TxOut:
    return TxOut(id=t.id, account_id=t.account_id, account=t.account.name, asset=_asset_out(t.asset),
                 trade_date=t.trade_date, kind=t.kind, quantity=t.quantity, price=t.price, amount=t.amount,
                 fee=t.fee, tax=t.tax, fx_rate=t.fx_rate, memo=t.memo)


def _validate_tx(body: TxIn) -> None:
    if body.kind in ("buy", "sell") and (body.quantity <= 0 or body.price <= 0):
        raise HTTPException(422, "매수, 매도는 수량과 단가 필요")
    if body.kind in ("dividend", "interest") and body.amount <= 0:
        raise HTTPException(422, "배당, 이자는 금액 필요")
    if body.kind == "price" and body.price <= 0:
        raise HTTPException(422, "평가가 갱신은 단가 필요")


def _check_ledger(db: Session, account_id: int) -> None:
    txs = list(db.scalars(select(Transaction).where(Transaction.account_id == account_id)))
    try:
        build_positions(txs)
    except ValueError as e:
        db.rollback()
        raise HTTPException(422, str(e)) from e


def _add_tx(db: Session, user: User, body: TxIn) -> Transaction:
    _validate_tx(body)
    _own_account(db, user, body.account_id)
    asset = visible_asset(db, body.asset_id, user.id)
    fx = body.fx_rate
    if fx is None:
        fx = fx_to_krw(db, asset.currency, body.trade_date)
        if fx is None:
            raise HTTPException(502, f"{body.trade_date} {asset.currency} 환율 조회 실패, fx_rate 직접 입력 필요")
    t = Transaction(**body.model_dump(exclude={"fx_rate"}), fx_rate=fx)
    db.add(t)
    db.flush()
    return t


@router.get("/transactions", response_model=list[TxOut])
def list_transactions(user: CurrentUser, db: SessionDep, account_id: int | None = None):
    q = select(Transaction).join(Account).where(Account.user_id == user.id)
    if account_id:
        q = q.where(Transaction.account_id == account_id)
    return [_tx_out(t) for t in db.scalars(q.order_by(Transaction.trade_date.desc(), Transaction.id.desc()))]


@router.post("/transactions", response_model=TxOut, status_code=201)
def create_transaction(body: TxIn, user: CurrentUser, db: SessionDep):
    t = _add_tx(db, user, body)
    _check_ledger(db, body.account_id)
    db.commit()
    return _tx_out(t)


@router.put("/transactions/{tx_id}", response_model=TxOut)
def update_transaction(tx_id: int, body: TxIn, user: CurrentUser, db: SessionDep):
    """거래 수정. 환율을 비우면: 날짜, 종목이 그대로면 기존 환율 유지, 바뀌었으면 새로 조회."""
    t = db.get(Transaction, tx_id)
    if not t or t.account.user_id != user.id:
        raise HTTPException(404, "거래 없음")
    _validate_tx(body)
    _own_account(db, user, body.account_id)
    asset = visible_asset(db, body.asset_id, user.id)
    fx = body.fx_rate
    if fx is None:
        if body.trade_date == t.trade_date and body.asset_id == t.asset_id:
            fx = t.fx_rate
        else:  # 쓰기 전에 조회 (시세 캐시는 별도 세션에서 저장)
            fx = fx_to_krw(db, asset.currency, body.trade_date)
            if fx is None:
                raise HTTPException(502, f"{body.trade_date} {asset.currency} 환율 조회 실패, fx_rate 직접 입력 필요")
    old_account = t.account_id
    for k, v in body.model_dump(exclude={"fx_rate"}).items():
        setattr(t, k, v)
    t.fx_rate = fx
    db.flush()
    for acc_id in {old_account, body.account_id}:
        _check_ledger(db, acc_id)
    db.commit()
    db.refresh(t)
    return _tx_out(t)


@router.delete("/transactions/{tx_id}", status_code=204)
def delete_transaction(tx_id: int, user: CurrentUser, db: SessionDep):
    t = db.get(Transaction, tx_id)
    if not t or t.account.user_id != user.id:
        raise HTTPException(404, "거래 없음")
    account_id = t.account_id
    db.delete(t)
    db.flush()
    _check_ledger(db, account_id)  # 매수를 지워 매도가 보유보다 많아지면 거부
    db.commit()


# ---------- CSV 가져오기 ----------
CSV_COLUMNS = ["date", "account", "kind", "provider", "symbol", "name", "asset_class", "currency",
               "quantity", "price", "amount", "fee", "tax", "fx_rate", "memo"]
CSV_TEMPLATE = (
    ",".join(CSV_COLUMNS) + "\n"
    "2026-01-05,토스 일반,buy,yahoo,SPY,S&P500 ETF,etf,USD,3,590.5,,0.5,,1450,\n"
    "2026-01-06,ISA,buy,krx,069500,KODEX 200,etf,KRW,10,56000,,,,,\n"
    "2026-02-01,업비트,buy,upbit,KRW-BTC,비트코인,crypto,KRW,0.01,140000000,,,,,\n"
    "2026-03-02,토스 일반,dividend,yahoo,SPY,,etf,USD,,,1.8,,0.27,1460,분기 배당\n"
)


@router.get("/transactions/csv-template")
def csv_template(_: CurrentUser):
    return {"columns": CSV_COLUMNS, "template": CSV_TEMPLATE}


@router.post("/transactions/import")
async def import_csv(file: UploadFile, user: CurrentUser, db: SessionDep, dry_run: bool = True):
    """한 행이라도 틀리면 아무것도 저장하지 않음. dry_run=true 로 먼저 확인.

    1단계: 모든 행을 읽고 통화, 환율을 미리 확정 (DB 에 쓰지 않음, 외부 조회만)
    2단계: 문제가 없으면 종목, 거래를 넣고 원장 검증 후 한 번에 커밋
    """
    raw = await file.read()
    if len(raw) > 2_000_000:
        raise HTTPException(413, "파일이 너무 큼 (2MB 이하)")
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig", errors="replace")))
    missing = {"date", "account", "kind", "provider", "symbol"} - set(reader.fieldnames or [])
    if missing:
        raise HTTPException(422, f"필수 열 없음: {', '.join(sorted(missing))}")
    accounts = {a.name: a for a in db.scalars(select(Account).where(Account.user_id == user.id))}
    f = lambda v: float(v) if v not in (None, "") else 0.0
    errors: list[dict] = []
    parsed: list[tuple[int, AssetIn, TxIn]] = []
    fx_cache: dict[tuple[str, date], float | None] = {}

    # 1단계
    for n, row in enumerate(reader, start=2):
        try:
            acc = accounts.get((row.get("account") or "").strip())
            if not acc:
                raise ValueError(f"계좌 '{row.get('account')}' 없음 (먼저 계좌 만들기)")
            ain = AssetIn(
                provider=row["provider"].strip(), symbol=row["symbol"].strip(), name=(row.get("name") or "").strip(),
                asset_class=(row.get("asset_class") or "other").strip(),
                currency=(row.get("currency") or "").strip().upper() or None,
            )
            existing = find_asset(db, ain.provider, ain.symbol, user.id)
            currency = existing.currency if existing else _resolve_currency(ain)
            ain.currency = currency
            tin = TxIn(
                account_id=acc.id, asset_id=0, trade_date=date.fromisoformat(row["date"].strip()),
                kind=row["kind"].strip(), quantity=f(row.get("quantity")), price=f(row.get("price")),
                amount=f(row.get("amount")), fee=f(row.get("fee")), tax=f(row.get("tax")),
                fx_rate=f(row.get("fx_rate")) or None, memo=(row.get("memo") or "")[:300],
            )
            _validate_tx(tin)
            if tin.fx_rate is None:
                key = (currency, tin.trade_date)
                if key not in fx_cache:
                    fx_cache[key] = fx_to_krw(db, currency, tin.trade_date)
                if fx_cache[key] is None:
                    raise ValueError(f"{tin.trade_date} {currency} 환율 조회 실패, fx_rate 열에 직접 입력 필요")
                tin.fx_rate = fx_cache[key]
            parsed.append((n, ain, tin))
        except HTTPException as e:
            errors.append({"line": n, "error": e.detail})
        except Exception as e:  # noqa: BLE001  행 단위 오류를 모아 보고
            errors.append({"line": n, "error": str(e)[:200]})
    if errors:
        return {"rows": len(parsed), "errors": errors, "saved": False}

    # 2단계 (외부 조회 없음)
    try:
        for _, ain, tin in parsed:
            tin.asset_id = get_or_create_asset(db, ain, user.id).id
            db.add(Transaction(**tin.model_dump()))
        db.flush()
        for acc_id in {t.account_id for _, _, t in parsed}:
            _check_ledger(db, acc_id)
    except HTTPException as e:
        db.rollback()
        return {"rows": len(parsed), "errors": [{"line": 0, "error": e.detail}], "saved": False}
    if dry_run:
        db.rollback()
        return {"rows": len(parsed), "errors": [], "saved": False}
    db.commit()
    return {"rows": len(parsed), "errors": [], "saved": True}


def _resolve_currency(ain: AssetIn) -> str:
    if ain.currency:
        return ain.currency
    if ain.provider in (MANUAL, "krx", "upbit"):
        return "KRW"
    p = get_provider(ain.provider)
    return p.currency(ain.symbol).upper() if hasattr(p, "currency") else "USD"


# ---------- 관심 종목 ----------
class WatchOut(BaseModel):
    id: int
    memo: str
    asset: AssetOut


def _next_pos(db, user_id: int, group: str) -> int:
    from sqlalchemy import func

    return (db.scalar(select(func.max(WatchItem.position)).where(WatchItem.user_id == user_id, WatchItem.group_name == group)) or 0) + 1


@router.get("/watchlist", response_model=list[WatchOut])
def list_watch(user: CurrentUser, db: SessionDep):
    rows = db.scalars(select(WatchItem).where(WatchItem.user_id == user.id).order_by(WatchItem.id))
    return [WatchOut(id=w.id, memo=w.memo, asset=_asset_out(w.asset)) for w in rows]


class WatchIn(BaseModel):
    asset_id: int
    memo: str = Field(default="", max_length=200)
    group_name: str = Field(default="관심 종목", min_length=1, max_length=40)


@router.post("/watchlist", response_model=WatchOut, status_code=201)
def add_watch(body: WatchIn, user: CurrentUser, db: SessionDep):
    a = visible_asset(db, body.asset_id, user.id)
    if db.scalar(select(WatchItem).where(WatchItem.user_id == user.id, WatchItem.asset_id == a.id, WatchItem.group_name == body.group_name)):
        raise HTTPException(409, "이미 이 묶음에 있음")
    w = WatchItem(user_id=user.id, asset_id=a.id, memo=body.memo, group_name=body.group_name, position=_next_pos(db, user.id, body.group_name))
    db.add(w)
    db.commit()
    return WatchOut(id=w.id, memo=w.memo, asset=_asset_out(a))


@router.delete("/watchlist/{watch_id}", status_code=204)
def remove_watch(watch_id: int, user: CurrentUser, db: SessionDep):
    w = db.get(WatchItem, watch_id)
    if not w or w.user_id != user.id:
        raise HTTPException(404, "관심 종목 없음")
    db.delete(w)
    db.commit()


@router.get("/watchlist/groups")
def watch_groups(_: CurrentUser):
    return [{"id": k, "name": g["name"], "items": [f"{n}" for _, _, n, _ in g["items"]]} for k, g in GROUPS.items()]


@router.post("/watchlist/groups/{group_id}")
def add_watch_group(group_id: str, user: CurrentUser, db: SessionDep):
    """추천 묶음을 한 번에 관심 종목으로 (이미 있는 건 건너뜀)."""
    g = GROUPS.get(group_id)
    if not g:
        raise HTTPException(404, "묶음 없음")
    have = {w.asset_id for w in db.scalars(select(WatchItem).where(WatchItem.user_id == user.id, WatchItem.group_name == g["name"]))}
    added = 0
    for provider, symbol, name, cls in g["items"]:
        currency = "USD" if provider == "yahoo" else "KRW"
        if provider == MANUAL:
            currency = "USD"
        a = get_or_create_asset(db, AssetIn(provider=provider, symbol=symbol, name=name, asset_class=cls, currency=currency), user.id)
        if a.id not in have:
            db.add(WatchItem(user_id=user.id, asset_id=a.id, group_name=g["name"], position=_next_pos(db, user.id, g["name"])))
            db.flush()
            have.add(a.id)
            added += 1
    db.commit()
    return {"added": added}


@router.get("/watchlist/onepage")
def watch_onepage(user: CurrentUser, db: SessionDep):
    seen: set[int] = set()
    items = []
    for w in db.scalars(select(WatchItem).where(WatchItem.user_id == user.id).order_by(WatchItem.id)):
        if w.asset_id not in seen:  # 여러 묶음에 있는 종목은 한 번만
            seen.add(w.asset_id)
            items.append((w.asset.provider, w.asset.symbol, w.asset.name or w.asset.symbol, w.asset.currency))
    rows = quote_rows(db, items)
    return {"rows": rows, "page": watch_quotes.build(rows).model_dump(mode="json")}
