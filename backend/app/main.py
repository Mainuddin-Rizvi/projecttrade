"""SMA Trading & Co — FastAPI application factory.

Feature routers are registered here as each phase lands. The legacy monolithic
`routes.py` is split into one router per feature under `app/api/`.
"""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse

from app.api import (
    accounts, audit, backtest, builder, fyers, health, market, risk, scheduler,
    strategies, symbols, telegram, trades,
)
from app.api.fyers import fyers_callback, fyers_login
from app.core.config import settings
from app.core.db import SessionLocal
from app.core.logging import configure_logging, get_logger
from app.db.seed import ensure_singletons, seed_demo

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging()
    logger.info("Starting %s v%s (%s)", settings.app_name, settings.app_version, settings.environment)
    # Ensure single-row config tables + optional demo seed exist.
    with SessionLocal() as db:
        try:
            ensure_singletons(db)
            seed_demo(db)
        except Exception as exc:  # pragma: no cover - startup resilience
            logger.warning("Startup seed skipped: %s", exc)
    # Re-register already-running paper strategies with the live engine, then start
    # the (credential-gated) FYERS tick feed.
    try:
        from app.db.repositories import StrategyRepository
        from app.domain.enums import ExecutionMode, StrategyStatus
        from app.execution.paper_live import live_paper_engine
        from app.marketdata.fyers_live import fyers_live_feed

        with SessionLocal() as db:
            for s in StrategyRepository(db).list():
                if s.status == StrategyStatus.RUNNING and s.mode == ExecutionMode.PAPER and s.symbol.strip():
                    live_paper_engine.register(s)
        fyers_live_feed.start()
    except Exception as exc:  # pragma: no cover
        logger.warning("Market feed startup skipped: %s", exc)
    yield
    logger.info("Shutting down %s", settings.app_name)


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ---- Feature routers (mounted under the configured API prefix) ----
    app.include_router(health.router, prefix=settings.api_prefix)
    # Phase 1 — core vertical slice
    app.include_router(strategies.router, prefix=settings.api_prefix)
    app.include_router(builder.router, prefix=settings.api_prefix)
    app.include_router(trades.router, prefix=settings.api_prefix)
    app.include_router(accounts.router, prefix=settings.api_prefix)
    app.include_router(risk.router, prefix=settings.api_prefix)
    app.include_router(scheduler.router, prefix=settings.api_prefix)
    # Phase 2 — market data & execution
    app.include_router(fyers.router, prefix=settings.api_prefix)
    app.include_router(symbols.router, prefix=settings.api_prefix)
    app.include_router(market.router, prefix=settings.api_prefix)
    # Phase 3 — Telegram Trade Bridge
    app.include_router(telegram.router, prefix=settings.api_prefix)
    # Phase 4 — Backtest + Audit & Reports
    app.include_router(backtest.router, prefix=settings.api_prefix)
    app.include_router(audit.router, prefix=settings.api_prefix)
    # Phase 5 router (minitrader) is added here.

    # Legacy-path aliases (no /api prefix): some FYERS apps were already registered
    # with a redirect_uri of /auth/fyers/callback against the old monolith. Same
    # handlers as /api/fyers/login|callback, just reachable at the old path too, so
    # an existing FYERS app registration doesn't need to be edited on FYERS' side.
    app.get("/auth/fyers/login")(fyers_login)
    app.get("/auth/fyers/callback", response_class=HTMLResponse)(fyers_callback)

    return app


app = create_app()
