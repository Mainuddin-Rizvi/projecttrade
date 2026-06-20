"""Health & metadata endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.db import get_db

router = APIRouter()


@router.get("/health")
def health(db: Session = Depends(get_db)) -> dict:
    db_ok = True
    db_error = ""
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:  # pragma: no cover - defensive
        db_ok = False
        db_error = str(exc)
    return {
        "status": "ok" if db_ok else "degraded",
        "app": settings.app_name,
        "version": settings.app_version,
        "environment": settings.environment,
        "database": {"connected": db_ok, "error": db_error},
    }


@router.get("/config/public")
def public_config() -> dict:
    """Non-secret config the frontend needs (capital ladder, market hours, brokers)."""
    from app.brokers.registry import broker_registry

    return {
        "app_name": settings.app_name,
        "version": settings.app_version,
        "capital_ladder": settings.capital_ladder_list,
        "default_capital": settings.default_capital,
        "market_open_time": settings.market_open_time,
        "market_close_time": settings.market_close_time,
        "supported_brokers": broker_registry.supported(),
    }
