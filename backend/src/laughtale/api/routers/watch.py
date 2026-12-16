"""관심 종목 표 (묶음별, 네이버 형식) + non-GAAP PER, 적정주가, 붙여넣기 가져오기."""

import logging
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException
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
from laughtale.billing.plans import requires
from laughtale.core.types import AssetClass
from laughtale.data.aliases import ALIASES, norm
from laughtale.data.base import DataProviderError
from laughtale.data.fundamentals import earnings
from laughtale.data.prices import get_bars
from laughtale.data.registry import get_provider
from laughtale.db.models import PriceBar, ValuationNote, WatchItem
from laughtale.modules.watch.board import EPS_BASIS, board_rows, valuation
from laughtale.modules.watch.multiples import ev_band, ev_now, peer_stats, peg, per_band, scenarios
from laughtale.modules.watch.notes import build as notes_page
from laughtale.modules.watch.notes import grade

log = logging.getLogger(__name__)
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
    a = get_or_create_asset(db, AssetIn(provider=it.provider, symbol=it.symbol, name=it.name, asset_class=it.asset_class, currency=currency), user_id)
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
            item = ItemIn(group=it.group, provider=MANUAL, symbol=f"manual:{it.line}"[:40], name=it.line,
                          asset_class=AssetClass.OTHER, currency="USD", memo="비상장 또는 직접 확인 필요")
        if _add(db, user.id, item):
            added += 1
        else:
            skipped += 1
    db.commit()
    return {"added": added, "skipped": skipped}


# ---------- 멀티플 분석 (계산 칸) ----------
def _own(db, user_id: int, item_id: int) -> WatchItem:
    w = db.get(WatchItem, item_id)
    if not w or w.user_id != user_id:
        raise HTTPException(404, "관심 종목 없음")
    return w


def _last_close(db, provider: str, symbol: str) -> float | None:
    return db.scalar(select(PriceBar.close).where(PriceBar.provider == provider, PriceBar.symbol == symbol)
                     .order_by(PriceBar.date.desc()).limit(1))


def _peers(db, user_id: int, me: WatchItem, sector: str) -> list[dict]:
    """내 관심 종목 전체에서 비교 대상: 같은 업종 (Yahoo 업종), 같은 묶음. 캐시된 자료만 씀 (빠름)."""
    groups: dict[int, set[str]] = {}
    assets = {}
    for w in _items(db, user_id):
        if w.asset.provider == MANUAL:
            continue
        groups.setdefault(w.asset_id, set()).add(w.group_name)
        assets[w.asset_id] = w.asset
    out = []
    for aid, a in assets.items():
        d = earnings.cached(db, a.provider, a.symbol)
        if not d:
            continue
        price = _last_close(db, a.provider, a.symbol)
        qs = [q["actual"] for q in d.get("quarters") or [] if q.get("actual") is not None]
        ttm = sum(qs) if len(qs) == 4 else None
        ev = ev_now(d, price) if price else {}
        out.append({"key": f"{a.provider}:{a.symbol}", "name": a.name or a.symbol, "sector": d.get("sector", ""),
                    "per": price / ttm if price and ttm and ttm > 0 else None, "ev": ev.get("multiple"),
                    "same_sector": bool(sector) and d.get("sector") == sector, "same_group": me.group_name in groups[aid],
                    "me": aid == me.asset_id})
    return out


def company_data(db, provider: str, symbol: str) -> tuple[dict, dict, list[tuple[date, float]]]:
    """실적(하루 한 번), 과거 이력, 11년 종가. 없으면 받아서 저장."""
    data = earnings.cached(db, provider, symbol)
    if data is None or "ebitda_q" not in data:
        earnings.store(db, provider, symbol, earnings.fetch(provider, symbol))
        db.commit()
        data = earnings.cached(db, provider, symbol)
    hist = earnings.cached(db, provider, symbol, earnings.HIST_SOURCE, earnings.HIST_TTL)
    if hist is None or not hist.get("_fresh"):
        earnings.store(db, provider, symbol, earnings.fetch_history(provider, symbol, data.get("yahoo")), earnings.HIST_SOURCE)
        db.commit()
        hist = earnings.cached(db, provider, symbol, earnings.HIST_SOURCE, earnings.HIST_TTL)
    today = date.today()
    try:
        bars = get_bars(db, provider, symbol, today - timedelta(days=365 * 11), today)
    except (DataProviderError, KeyError, ValueError) as e:
        raise HTTPException(502, f"시세 조회 실패: {e}") from e
    if not bars:
        raise HTTPException(502, "시세 없음")
    closes = [(b.date, b.close) for b in bars]
    return data, hist, closes


@router.get("/items/{item_id}/analysis", dependencies=[Depends(requires("valuation"))])
def analysis(item_id: int, user: CurrentUser, db: SessionDep):
    w = _own(db, user.id, item_id)
    a = w.asset
    if a.provider == MANUAL:
        raise HTTPException(400, "비상장 종목은 시세가 없어 계산 안 함")
    data, hist, closes = company_data(db, a.provider, a.symbol)
    price = closes[-1][1]
    v = valuation(price, data, None, "+1y")
    est = data.get("estimate") or {}
    eps_options = {"+1y": (est.get("+1y") or {}).get("avg"), "0y": (est.get("0y") or {}).get("avg"), "ttm": v["eps_ttm"]}
    analysts = {k: (est.get(k) or {}).get("n") for k in ("+1y", "0y")}
    pb = per_band(hist.get("eps") or [], closes, a.currency)
    ev = ev_now(data, price)
    eb = ev_band(hist, closes)
    peers = _peers(db, user.id, w, data.get("sector", ""))
    same = [p for p in peers if p["same_sector"]]
    basis_ko = f"같은 업종 ({data.get('sector')})"
    if len(same) < 3:
        same, basis_ko = [p for p in peers if p["same_group"]], f"같은 묶음 ({w.group_name})"
    for p in peers:
        p["in_set"] = p in same
    me_key = f"{a.provider}:{a.symbol}"
    saved = w.scenarios or {}
    return {
        "key": f"{a.provider}:{a.symbol}", "name": a.name or a.symbol, "currency": a.currency, "price": price,
        "price_date": closes[-1][0].isoformat(), "sector": data.get("sector", ""), "industry": data.get("industry", ""),
        "group": w.group_name, "yahoo": data.get("yahoo"), "fetched_at": data.get("_at"),
        "per": {"current": v["per"], "eps_ttm": v["eps_ttm"], "eps": eps_options, "analysts": analysts,
                "quarters": (v["calc"] or {}).get("quarters", []), "method": (v["calc"] or {}).get("method", []),
                "issue": (v["calc"] or {}).get("issue", ""), "band": pb,
                "peg": peg(v["per"], (data.get("growth") or {}).get("+1y")),
                "peers": {**peer_stats(same, me_key, "per"), "basis": basis_ko},
                "scenarios": scenarios(pb, v["per"], saved.get("per"))},
        "ev": {**ev, "band": eb, "peers": {**peer_stats(same, me_key, "ev"), "basis": basis_ko},
               "scenarios": scenarios(eb, ev.get("multiple"), saved.get("ev"))},
        "peers": peers,
        "notes": _notes(db, user.id, a.id),
    }


class ScenarioIn(BaseModel):
    method: str = Field(pattern="^(per|ev)$")
    bear: float | None = Field(default=None, gt=0, le=2000)
    base: float | None = Field(default=None, gt=0, le=2000)
    bull: float | None = Field(default=None, gt=0, le=2000)


@router.put("/items/{item_id}/scenarios")
def save_scenarios(item_id: int, body: ScenarioIn, user: CurrentUser, db: SessionDep):
    """비관, 기준, 낙관 배수 저장. 셋 다 비우면 기본값 (과거 범위) 으로. PER 기준값은 표의 적정주가에도 씀."""
    w = _own(db, user.id, item_id)
    sc = dict(w.scenarios or {})
    vals = {"bear": body.bear, "base": body.base, "bull": body.bull}
    if all(x is None for x in vals.values()):
        sc.pop(body.method, None)
    else:
        sc[body.method] = vals
    w.scenarios = sc or None
    if body.method == "per":
        w.target_per = body.base
    db.commit()
    return {"ok": True}


# ---------- 판단 기록 ----------
def _closes_since(db, provider: str, symbol: str, since: date) -> list[tuple[date, float]]:
    try:
        return [(b.date, b.close) for b in get_bars(db, provider, symbol, since - timedelta(days=7), date.today())]
    except (DataProviderError, KeyError, ValueError):
        return []


def _note_row(db, n: ValuationNote) -> dict:
    created = n.created_at.date()
    g = grade({"price_at": n.price_at, "fair": n.fair, "created": created}, _closes_since(db, n.asset.provider, n.asset.symbol, created))
    return {"id": n.id, "date": created.isoformat(), "key": f"{n.asset.provider}:{n.asset.symbol}", "name": n.asset.name or n.asset.symbol,
            "currency": n.asset.currency, "method": n.method, "method_ko": "PER" if n.method == "per" else "EV/EBITDA",
            "multiple": n.multiple, "metric": n.metric, "metric_label": n.metric_label, "price_at": n.price_at, "fair": n.fair,
            "scenarios": n.scenarios, "memo": n.memo, **g, "reached_txt": g["reached"] or "아직"}


def _notes(db, user_id: int, asset_id: int | None = None) -> list[dict]:
    q = select(ValuationNote).where(ValuationNote.user_id == user_id)
    if asset_id is not None:
        q = q.where(ValuationNote.asset_id == asset_id)
    return [_note_row(db, n) for n in db.scalars(q.order_by(ValuationNote.created_at.desc()))]


class NoteIn(BaseModel):
    item_id: int
    method: str = Field(pattern="^(per|ev_ebitda)$")
    multiple: float = Field(gt=0, le=2000)
    metric: float | None = None
    metric_label: str = Field(default="", max_length=40)
    price_at: float = Field(gt=0)
    fair: float = Field(gt=0)
    scenarios: dict | None = None
    memo: str = Field(default="", max_length=2000)


@router.post("/notes", status_code=201)
def add_note(body: NoteIn, user: CurrentUser, db: SessionDep):
    w = _own(db, user.id, body.item_id)
    n = ValuationNote(user_id=user.id, asset_id=w.asset_id, method=body.method, multiple=body.multiple, metric=body.metric,
                      metric_label=body.metric_label, price_at=body.price_at, fair=body.fair, scenarios=body.scenarios, memo=body.memo)
    db.add(n)
    db.commit()
    return _note_row(db, n)


@router.delete("/notes/{note_id}", status_code=204)
def delete_note(note_id: int, user: CurrentUser, db: SessionDep):
    n = db.get(ValuationNote, note_id)
    if not n or n.user_id != user.id:
        raise HTTPException(404, "기록 없음")
    db.delete(n)
    db.commit()


@router.get("/notes/onepage")
def notes_onepage(user: CurrentUser, db: SessionDep):
    rows = _notes(db, user.id)
    return {"rows": rows, "page": notes_page(rows).model_dump(mode="json")}


# ---------- 비상장 → 상장 확인 ----------
_listing_cache: dict[str, tuple[float, dict | None]] = {}
LISTING_TTL = 6 * 3600.0


def _clean_name(name: str) -> str:
    return re.sub(r"\(.*?\)", "", name).strip()


def find_listing(name: str, symbol: str) -> dict | None:
    """비상장 종목 이름으로 상장 여부 찾기: 내장 목록 (한글) → Yahoo 검색 (영문 이름, 적어 둔 기호).

    개별 주식이고 이름이 겹칠 때만 후보로 (레버리지 ETF, 선물 제외). 확정은 사용자가 화면에서.
    """
    import time

    key = f"{name}|{symbol}"
    hit = _listing_cache.get(key)
    if hit and time.monotonic() - hit[0] < LISTING_TTL:
        return hit[1]
    q = _clean_name(name)
    queries = [q, symbol.removeprefix("manual:")]
    found = None
    for prov, sym, nm, cls, extra in ALIASES:  # 한글 이름은 내장 목록에서
        if prov != "krx" and cls == "equity" and norm(q) in (norm(nm), *(norm(e) for e in extra)):
            found = {"provider": prov, "symbol": sym, "name": nm, "asset_class": cls, "currency": "USD", "listed_name": nm}
            break
    if found is None:
        for text in dict.fromkeys(x for x in queries if x):
            try:
                hits = get_provider("yahoo").search(text)
            except Exception as e:  # noqa: BLE001
                log.info("상장 확인 검색 실패 %s: %s", text, e)
                continue
            for i in hits[:5]:
                if i.asset_class != AssetClass.EQUITY or "." in i.symbol or "=" in i.symbol:
                    continue
                if norm(text) in norm(i.name) or norm(i.name).startswith(norm(text)[:6]):
                    found = {"provider": "yahoo", "symbol": i.symbol, "name": q, "asset_class": "equity",
                             "currency": i.currency or "USD", "listed_name": i.name}
                    break
            if found:
                break
    _listing_cache[key] = (time.monotonic(), found)
    return found


@router.get("/listing-check")
def listing_check(user: CurrentUser, db: SessionDep):
    """내 관심 종목 중 비상장 (이름만) 종목이 그 사이 상장했는지. 화면 위쪽 알림용."""
    out, seen = [], set()
    for w in _items(db, user.id):
        a = w.asset
        if a.provider != MANUAL or a.id in seen:
            continue
        seen.add(a.id)
        c = find_listing(a.name or a.symbol, a.symbol)
        if c:
            out.append({"asset_id": a.id, "name": a.name, "groups": sorted({x.group_name for x in _items(db, user.id) if x.asset_id == a.id}),
                        "candidate": c})
    return out


class ConvertIn(BaseModel):
    asset_id: int  # 바꿀 비상장 자산
    provider: str
    symbol: str = Field(min_length=1, max_length=40)
    name: str = Field(default="", max_length=200)
    currency: str | None = None


@router.post("/convert")
def convert_listed(body: ConvertIn, user: CurrentUser, db: SessionDep):
    """비상장 자산을 담은 내 관심 종목을 상장 종목으로 바꿈 (묶음, 순서, 메모 유지). 이미 같은 묶음에 있으면 비상장 쪽만 지움."""
    new = get_or_create_asset(db, AssetIn(provider=body.provider, symbol=body.symbol, name=body.name, asset_class=AssetClass.EQUITY,
                                          currency=body.currency or ("KRW" if body.provider == "krx" else "USD")), user.id)
    changed = removed = 0
    for w in [w for w in _items(db, user.id) if w.asset_id == body.asset_id]:
        if w.asset.provider != MANUAL:
            raise HTTPException(400, "비상장 종목만 바꿀 수 있음")
        dup = db.scalar(select(WatchItem).where(WatchItem.user_id == user.id, WatchItem.asset_id == new.id, WatchItem.group_name == w.group_name))
        if dup:
            db.delete(w)
            removed += 1
        else:
            w.asset_id = new.id
            w.memo = (w.memo + " " if w.memo else "") + f"{date.today().isoformat()} 상장 확인, {body.symbol} 로 전환"
            changed += 1
    db.commit()
    return {"changed": changed, "removed": removed}
