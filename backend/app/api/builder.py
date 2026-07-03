"""Multi-condition Strategy Builder — catalog + create (paths preserved)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.domain.schemas import StrategyBuilderRequest
from app.services.strategy_service import StrategyError, StrategyService

router = APIRouter(tags=["builder"])


@router.get("/strategy-builder/catalog")
def strategy_builder_catalog():
    """Everything the builder UI needs: indicators, candle fields, operators,
    timeframes (per condition/action), and the full stop/trailing mode catalog."""
    # Stop Loss and Trailing Stop Loss share an identical option set (mirrored).
    stop_modes = [
        {"id": "PERCENT", "label": "Percent"},
        {"id": "POINTS", "label": "Fixed (points)"},
        {"id": "BUYING_CANDLE_LOW", "label": "Buying Candle Low"},
        {"id": "PREVIOUS_FRACTAL_LOW", "label": "Previous Fractal Low"},
        {"id": "SWING_LOW", "label": "Swing Low"},
        {"id": "SWING_HIGH_CANDLE_LOW", "label": "WF High Candle Low"},
        {"id": "EVERY_CANDLE_LOW", "label": "Every Candle Low"},
        {"id": "PREVIOUS_CANDLE_LOW", "label": "Previous Candle Low"},
        {"id": "PREVIOUS_N_CANDLE_LOW", "label": "Previous N-Candle Low"},
    ]
    target_modes = [
        {"id": "PERCENT", "label": "Percent"},
        {"id": "POINTS", "label": "Fixed (points)"},
        {"id": "PREVIOUS_FRACTAL_HIGH", "label": "Previous Fractal High"},
        {"id": "PREVIOUS_SWING_HIGH", "label": "Previous Swing High"},
    ]
    profit_lock_modes = [
        {"id": "POINTS", "label": "Fixed (points)"},
        {"id": "PERCENT", "label": "Percent"},
        {"id": "RECENT_SWING_LOW", "label": "Recent Swing Low"},
    ]
    return {
        "indicators": [
            {"id": "RSI", "label": "RSI", "fields": ["VALUE"], "defaults": {"length": 14}},
            {"id": "WILLIAMS_FRACTAL", "label": "Williams Fractal", "fields": ["SWING_HIGH", "SWING_LOW"], "defaults": {"bars": 2}},
            {"id": "SMA", "label": "Simple Moving Average", "fields": ["VALUE"], "defaults": {"length": 20}},
            {"id": "EMA", "label": "Exponential Moving Average", "fields": ["VALUE"], "defaults": {"length": 20}},
            {"id": "MACD", "label": "MACD", "fields": ["MACD", "SIGNAL", "HISTOGRAM"], "defaults": {"fast": 12, "slow": 26, "signal": 9}},
            {"id": "BOLLINGER_BANDS", "label": "Bollinger Bands", "fields": ["UPPER", "MIDDLE", "LOWER"], "defaults": {"length": 20, "deviation": 2}},
            {"id": "SUPERTREND", "label": "Supertrend", "fields": ["VALUE", "DIRECTION"], "defaults": {"length": 10, "multiplier": 3}},
            {"id": "ATR", "label": "ATR", "fields": ["VALUE"], "defaults": {"length": 14}},
            {"id": "VWAP", "label": "VWAP", "fields": ["VALUE"], "defaults": {}},
            {"id": "VOLUME", "label": "Volume", "fields": ["VALUE", "AVERAGE"], "defaults": {"length": 20}},
            {"id": "OBV", "label": "On-Balance Volume", "fields": ["VALUE"], "defaults": {}},
            {"id": "VOLUME_MA", "label": "Volume Moving Average", "fields": ["VALUE"], "defaults": {"length": 20}},
        ],
        "candle_fields": ["OPEN", "HIGH", "LOW", "CLOSE", "VOLUME"],
        "operators": [
            "CROSSES_ABOVE", "CROSSES_BELOW", "GREATER_THAN", "LESS_THAN",
            "EQUALS", "BREAKS_ABOVE", "BREAKS_BELOW",
        ],
        # Legacy timeframe strings kept for compatibility; the editor uses units below.
        "timeframes": ["1m", "3m", "5m", "15m", "30m", "60m", "D", "W", "M"],
        "timeframe_units": ["SEC", "MIN", "DAILY", "WEEKLY", "MONTHLY"],
        "value_basis": ["PERCENT", "FIXED"],
        # Per-leg order types (Entry / SL / Target / TSL / Profit Trailing).
        "order_types": ["LIMIT", "MARKET"],
        # Buffer box units: percent, points, or round-up-to-integer (Rnd↑).
        "buffer_units": ["PERCENT", "POINTS", "ROUND_UP"],
        "capital_presets": [10000, 25000, 50000, 100000, 200000, 500000, 1000000],
        "exchanges": ["ALL", "NSE", "BSE", "MCX"],
        "execution_modes": ["PAPER", "LIVE"],
        "condition_sources": ["INDICATOR", "CANDLE"],
        "condition_logic": ["ALL", "ANY"],
        # Trailing mirrors Stop Loss exactly (item 6).
        "stop_loss_modes": stop_modes,
        "trailing_modes": stop_modes,
        "target_modes": target_modes,
        "profit_lock_modes": profit_lock_modes,
        "rounding_rule": {
            "fraction_above_half": "Round down to integer",
            "fraction_half_or_below": "Round down and subtract 1 point",
        },
    }


@router.post("/strategy-builder")
def build_strategy(payload: StrategyBuilderRequest, db: Session = Depends(get_db)):
    try:
        return StrategyService(db).build(payload)
    except StrategyError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc))
