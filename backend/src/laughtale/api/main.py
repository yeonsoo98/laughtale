from contextlib import asynccontextmanager

from fastapi import FastAPI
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
    records,
    tax,
    valuation,
    watch,
)
from laughtale.core.config import get_settings
from laughtale.core.logging import setup_logging
from laughtale.db.base import init_db


@asynccontextmanager
async def lifespan(_: FastAPI):
    setup_logging()
    init_db()
    yield


def create_app() -> FastAPI:
    s = get_settings()
    app = FastAPI(title="laughtale", version=__version__, lifespan=lifespan,
                  docs_url="/api/docs", openapi_url="/api/openapi.json")
    app.add_middleware(CORSMiddleware, allow_origins=s.cors_origins, allow_credentials=True,
                       allow_methods=["*"], allow_headers=["*"])
    for r in (auth.router, market.router, analysis.router, accounts.router, portfolio.router, records.router, tax.router, backtest.router, valuation.router, forecast.router, watch.router):
        app.include_router(r, prefix="/api")

    @app.get("/api/health")
    def health():
        return {"status": "ok", "version": __version__}

    return app


app = create_app()
