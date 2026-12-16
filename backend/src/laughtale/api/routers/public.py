"""로그인 없이 쓰는 API. '그때 샀다면' 체험 한 가지만. 종목은 정해진 목록, 횟수 제한, 결과 재사용."""

import time
from collections import OrderedDict, defaultdict
from datetime import date

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from laughtale.auth.deps import SessionDep
from laughtale.modules.backtest import onepage
from laughtale.modules.backtest.presets import NAMES
from laughtale.modules.backtest.strategies import CASH
from laughtale.modules.backtest.whatif import whatif

router = APIRouter(prefix="/public", tags=["public"])

OPTIONS = {k: v for k, v in NAMES.items() if k != CASH}
MAX_KEYS, MIN_DATE = 5, date(2000, 1, 1)
_HITS: dict[str, list[float]] = defaultdict(list)
MAX_HITS, WINDOW = 30, 600  # 같은 IP 10분에 30번
_CACHE: OrderedDict[tuple, dict] = OrderedDict()
MAX_CACHE = 300


class TryIn(BaseModel):
    keys: list[str] = Field(min_length=1, max_length=MAX_KEYS)
    buy_date: date
    amount: float = Field(default=1_000_000, ge=10_000, le=10_000_000_000)


@router.get("/whatif/options")
def options():
    return [{"key": k, "name": v} for k, v in OPTIONS.items()]


@router.post("/whatif")
def try_whatif(body: TryIn, request: Request, db: SessionDep):
    keys = list(dict.fromkeys(body.keys))
    if any(k not in OPTIONS for k in keys):
        raise HTTPException(422, "체험은 목록에 있는 종목만")
    if not MIN_DATE <= body.buy_date < date.today():
        raise HTTPException(422, "매수일은 2000년부터 어제까지")
    cache_key = (tuple(keys), body.buy_date, body.amount, date.today())
    if cache_key in _CACHE:
        _CACHE.move_to_end(cache_key)
        return _CACHE[cache_key]
    ip, now = request.client.host if request.client else "-", time.time()
    _HITS[ip] = [t for t in _HITS[ip] if now - t < WINDOW]
    if len(_HITS[ip]) >= MAX_HITS:
        raise HTTPException(429, "요청이 많음, 10분 뒤 다시 시도")
    _HITS[ip].append(now)
    try:
        result = whatif(db, keys, body.buy_date, body.amount, "KRW")
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    out = {"page": onepage.build_whatif(result).model_dump(mode="json")}
    _CACHE[cache_key] = out
    if len(_CACHE) > MAX_CACHE:
        _CACHE.popitem(last=False)
    return out
