"""Broker symbol master: search, index options, expiries, stocks, refresh."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.symbols.fyers_symbols import (
    current_week_index_options,
    index_option_expiries,
    index_options,
    list_stocks,
    refresh_symbol_master,
    search_symbols,
    symbol_status,
)

router = APIRouter(tags=["symbols"])


def _guard(fn):
    try:
        return fn()
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/symbols/status")
def symbols_status():
    return symbol_status()


@router.post("/symbols/refresh")
def symbols_refresh():
    return _guard(refresh_symbol_master)


@router.get("/symbols/refresh")
def symbols_refresh_get():
    return _guard(refresh_symbol_master)


@router.get("/symbols/stocks")
def symbols_stocks(exchange: str = "ALL", limit: int = 5000):
    return _guard(lambda: list_stocks(exchange=exchange, limit=limit))


@router.get("/symbols/index-options/current-week")
def symbols_current_week(underlying: str = "ALL", limit: int = 10000):
    return _guard(lambda: current_week_index_options(underlying=underlying, limit=limit))


@router.get("/symbols/index-options")
def symbols_index_options(underlying: str = "ALL", expiry: str | None = None, q: str = "", limit: int = 50):
    return _guard(lambda: index_options(underlying=underlying, expiry=expiry, query=q, limit=limit))


@router.get("/symbols/index-options/expiries")
def symbols_expiries(underlying: str = "ALL"):
    return _guard(lambda: index_option_expiries(underlying=underlying))


@router.get("/symbols/search")
def symbols_search(q: str, limit: int = 25, exchange: str = "ALL", underlying: str = "ALL", expiry: str | None = None, asset_type: str = "ALL"):
    return _guard(lambda: search_symbols(query=q, limit=limit, exchange=exchange, underlying=underlying, expiry=expiry, asset_type=asset_type))
