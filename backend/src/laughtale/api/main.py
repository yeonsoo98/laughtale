from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from laughtale import __version__
from laughtale.api.routers import (
    accounts,
    analysis,
    auth,
    backtest,
    forecast,
    market,
    portfolio,
    public,
    records,
    tax,
    valuation,
    watch,
)
from laughtale.billing.plans import requires
from laughtale.core.config import check_production, get_settings
from laughtale.core.logging import setup_logging
from laughtale.db.base import init_db


@asynccontextmanager
async def lifespan(_: FastAPI):
    setup_logging()
    init_db()
    yield


def create_app() -> FastAPI:
    s = get_settings()
    check_production(s)
    app = FastAPI(title="laughtale", version=__version__, lifespan=lifespan,
                  docs_url="/api/docs", openapi_url="/api/openapi.json")
    app.add_middleware(CORSMiddleware, allow_origins=s.cors_origins, allow_credentials=True,
                       allow_methods=["*"], allow_headers=["*"])
    for r in (auth.router, auth.plans_router, public.router, market.router, analysis.router, accounts.router,
              portfolio.router, records.router, watch.router):
        app.include_router(r, prefix="/api")
    # 이용권으로 나눌 수 있는 기능 (LT_ENFORCE_PLANS=true 일 때만 제한)
    for r, feature in ((tax.router, "tax"), (backtest.router, "backtest"),
                       (valuation.router, "valuation"), (forecast.router, "forecast")):
        app.include_router(r, prefix="/api", dependencies=[Depends(requires(feature))])

    @app.get("/api/health")
    def health():
        return {"status": "ok", "version": __version__}

    return app


app = create_app()
