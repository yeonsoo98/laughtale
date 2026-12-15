from datetime import date, timedelta

from fastapi import APIRouter, HTTPException

from laughtale.auth.deps import CurrentUser, SessionDep
from laughtale.core.types import Bar, Instrument
from laughtale.data.base import DataProviderError
from laughtale.data.prices import get_bars
from laughtale.data.registry import get_provider, list_providers

router = APIRouter(prefix="/market", tags=["market"])


@router.get("/providers")
def providers(_: CurrentUser):
    return [
        {"name": p.name, "asset_classes": sorted(p.asset_classes),
         "requires_key": p.requires_key, "available": p.is_available()}
        for p in list_providers()
    ]


@router.get("/bars", response_model=list[Bar])
def bars(
    _: CurrentUser, db: SessionDep,
    provider: str, symbol: str,
    start: date | None = None,  # 기본 1년 전
    end: date | None = None,
):
    start = start or date.today() - timedelta(days=365)
    try:
        get_provider(provider)
        return get_bars(db, provider, symbol, start, end)
    except KeyError as e:
        raise HTTPException(404, str(e)) from e
    except DataProviderError as e:
        raise HTTPException(502, str(e)) from e


@router.get("/search", response_model=list[Instrument])
def search(_: CurrentUser, provider: str, q: str):
    try:
        return get_provider(provider).search(q)
    except KeyError as e:
        raise HTTPException(404, str(e)) from e
