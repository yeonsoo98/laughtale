"""관심 종목 표 (묶음별, 네이버 형식) + non-GAAP PER, 적정주가, 붙여넣기 가져오기."""

import re
from concurrent.futures import ThreadPoolExecutor

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select

from laughtale.api.routers.accounts import (
    MANUAL,
    AssetIn,
    _next_pos,
    get_or_create_asset,
    local_hits,
    merge_hits,
    remote_hits,
)
from laughtale.auth.deps import CurrentUser, SessionDep
from laughtale.core.types import AssetClass
from laughtale.db.models import WatchItem
from laughtale.modules.watch.board import EPS_BASIS, board_rows

router = APIRouter(prefix="/watch", tags=["watch"])
DEFAULT_GROUP = "관심 종목"


def _items(db, user_id: int, group: str | None = None) -> list[WatchItem]:
    q = select(WatchItem).where(WatchItem.user_id == user_id)
    if group:
        q = q.where(WatchItem.group_name == group)
    return list(db.scalars(q.order_by(WatchItem.position, WatchItem.id)))


def _groups(db, user_id: int) -> list[dict]:
    out: dict[str, int] = {}
    for w in _items(db, user_id):
        out[w.group_name] = out.get(w.group_name, 0) + 1
    order = sorted(out, key=lambda g: min(w.id for w in _items(db, user_id, g)))  # 먼저 만든 묶음이 앞
    return [{"name": g, "count": out[g]} for g in order]


@router.get("/groups")
def groups(user: CurrentUser, db: SessionDep):
    return _groups(db, user.id)


@router.get("/board")
def board(user: CurrentUser, db: SessionDep, group: str | None = None, refresh: bool = False, basis: str = "+1y"):
    if basis not in EPS_BASIS:
        raise HTTPException(400, f"basis 는 {', '.join(EPS_BASIS)} 중 하나")
    groups = _groups(db, user.id)
    if group is None and groups:
        group = groups[0]["name"]
    ws = _items(db, user.id, group) if group else []
    items = [{"id": w.id, "provider": w.asset.provider, "symbol": w.asset.symbol, "name": w.asset.name or w.asset.symbol,
              "currency": w.asset.currency, "target_per": w.target_per, "memo": w.memo} for w in ws]
    return {"groups": groups, "group": group, "basis": basis, "rows": board_rows(db, items, refresh=refresh, basis=basis)}


class ItemIn(BaseModel):
    group: str = Field(default=DEFAULT_GROUP, min_length=1, max_length=40)
    provider: str
    symbol: str = Field(min_length=1, max_length=40)
    name: str = Field(default="", max_length=200)
    asset_class: AssetClass = AssetClass.EQUITY
    currency: str | None = None
    memo: str = Field(default="", max_length=200)


def _add(db, user_id: int, it: ItemIn) -> WatchItem | None:
    currency = it.currency or ("KRW" if it.provider in ("krx", "upbit") else "USD")
    a = get_or_create_asset(db, AssetIn(provider=it.provider, symbol=it.symbol, name=it.name, asset_class=it.asset_class, currency=currency))
    if db.scalar(select(WatchItem).where(WatchItem.user_id == user_id, WatchItem.asset_id == a.id, WatchItem.group_name == it.group)):
        return None
    w = WatchItem(user_id=user_id, asset_id=a.id, group_name=it.group, position=_next_pos(db, user_id, it.group), memo=it.memo)
    db.add(w)
    db.flush()
    return w


@router.post("/items", status_code=201)
def add_item(body: ItemIn, user: CurrentUser, db: SessionDep):
    w = _add(db, user.id, body)
    if w is None:
        raise HTTPException(409, "이미 이 묶음에 있음")
    db.commit()
    return {"id": w.id}


class ItemPatch(BaseModel):
    target_per: float | None = Field(default=None, ge=0, le=1000)  # 0 이나 비우면 지금 PER
    memo: str | None = Field(default=None, max_length=200)
    clear_target: bool = False


@router.patch("/items/{item_id}")
def patch_item(item_id: int, body: ItemPatch, user: CurrentUser, db: SessionDep):
    w = db.get(WatchItem, item_id)
    if not w or w.user_id != user.id:
        raise HTTPException(404, "관심 종목 없음")
    if body.clear_target:
        w.target_per = None
    elif body.target_per is not None:
        w.target_per = body.target_per or None
    if body.memo is not None:
        w.memo = body.memo
    db.commit()
    return {"ok": True}


@router.delete("/items/{item_id}", status_code=204)
def delete_item(item_id: int, user: CurrentUser, db: SessionDep):
    w = db.get(WatchItem, item_id)
    if not w or w.user_id != user.id:
        raise HTTPException(404, "관심 종목 없음")
    db.delete(w)
    db.commit()


class OrderIn(BaseModel):
    ids: list[int]


@router.post("/order")
def reorder(body: OrderIn, user: CurrentUser, db: SessionDep):
    for pos, i in enumerate(body.ids, 1):
        w = db.get(WatchItem, i)
        if w and w.user_id == user.id:
            w.position = pos
    db.commit()
    return {"ok": True}


class GroupPatch(BaseModel):
    name: str = Field(min_length=1, max_length=40)


@router.patch("/groups/{name}")
def rename_group(name: str, body: GroupPatch, user: CurrentUser, db: SessionDep):
    if body.name != name and any(g["name"] == body.name for g in _groups(db, user.id)):
        raise HTTPException(409, "같은 이름의 묶음이 있음")
    for w in _items(db, user.id, name):
        w.group_name = body.name
    db.commit()
    return {"ok": True}


@router.delete("/groups/{name}", status_code=204)
def delete_group(name: str, user: CurrentUser, db: SessionDep):
    for w in _items(db, user.id, name):
        db.delete(w)
    db.commit()


# ---------- 붙여넣기 가져오기 ----------
class PasteIn(BaseModel):
    text: str = Field(max_length=20000)


def parse_paste(text: str) -> list[tuple[str, str]]:
    """빈 줄 다음 첫 줄 (또는 맨 첫 줄) = 묶음 이름, 나머지 줄 = 종목. 반환 (묶음, 줄)."""
    out, group, fresh = [], DEFAULT_GROUP, True
    for raw in text.splitlines():
        line = raw.strip().lstrip("-*").strip()
        if not line:
            fresh = True
            continue
        if fresh:
            group, fresh = line[:40], False
            continue
        out.append((group, line[:100]))
    return out


def _query(line: str) -> str:
    """'CEG(SMR)' → 'CEG', 'Nuscale Power Corp' → 'Nuscale Power'."""
    q = re.sub(r"\(.*?\)", "", line).strip()
    q = re.sub(r"\b(corp|corporation|inc|holdings?|ltd|co)\.?$", "", q, flags=re.IGNORECASE).strip()
    return q or line


@router.post("/import/preview")
def import_preview(body: PasteIn, user: CurrentUser, db: SessionDep):
    """줄마다 후보 종목 (최대 5). 첫 후보를 기본 선택, 후보가 없으면 '비상장으로 메모만' 선택지."""
    lines = parse_paste(body.text)
    if len(lines) > 200:
        raise HTTPException(400, "한 번에 200줄까지")

    # 1) 내장 목록, 등록 종목에서 정확히 (또는 앞부분이) 맞으면 바로  2) 아니면 외부 검색 (DB 없이 동시에)
    local = [[h for h in local_hits(db, _query(ln)) if h[0] <= 1] for _, ln in lines]
    todo = [i for i, h in enumerate(local) if not h]

    def remote(i: int) -> list[tuple]:
        try:
            return remote_hits(_query(lines[i][1]))
        except Exception:  # noqa: BLE001
            return []

    with ThreadPoolExecutor(max_workers=6) as ex:
        for i, hits in zip(todo, ex.map(remote, todo), strict=True):
            local[i] = hits
    found = [[x.model_dump(mode="json") for x in merge_hits(h, 5)] for h in local]
    return {"rows": [{"group": g, "line": ln, "candidates": c} for (g, ln), c in zip(lines, found, strict=True)]}


class ImportItem(BaseModel):
    group: str = Field(min_length=1, max_length=40)
    line: str = Field(max_length=100)
    provider: str | None = None  # 없으면 비상장 (manual) 으로 이름만
    symbol: str | None = None
    name: str = ""
    asset_class: AssetClass = AssetClass.EQUITY
    currency: str | None = None


class ImportIn(BaseModel):
    items: list[ImportItem] = Field(max_length=200)


@router.post("/import")
def import_commit(body: ImportIn, user: CurrentUser, db: SessionDep):
    added = skipped = 0
    for it in body.items:
        if it.provider and it.symbol:
            item = ItemIn(group=it.group, provider=it.provider, symbol=it.symbol, name=it.name or it.line,
                          asset_class=it.asset_class, currency=it.currency)
        else:
            item = ItemIn(group=it.group, provider=MANUAL, symbol=f"manual:{it.line}", name=it.line,
                          asset_class=AssetClass.OTHER, currency="USD", memo="비상장 또는 직접 확인 필요")
        if _add(db, user.id, item):
            added += 1
        else:
            skipped += 1
    db.commit()
    return {"added": added, "skipped": skipped}
