"""SMA Trading & Co — FastAPI application factory.

Feature routers are registered here as each phase lands. The legacy monolithic
`routes.py` is split into one router per feature under `app/api/`.
"""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import accounts, health, risk, scheduler, strategies, trades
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
    app.include_router(trades.router, prefix=settings.api_prefix)
    app.include_router(accounts.router, prefix=settings.api_prefix)
    app.include_router(risk.router, prefix=settings.api_prefix)
    app.include_router(scheduler.router, prefix=settings.api_prefix)
    # Phase 2+ routers are added here: symbols, fyers, paper, backtest, audit,
    # telegram, minitrader.

    return app


app = create_app()
