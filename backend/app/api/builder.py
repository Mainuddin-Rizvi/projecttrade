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
        ],
        "candle_fields": ["OPEN", "HIGH", "LOW", "CLOSE"],
        "operators": [
            "CROSSES_ABOVE", "CROSSES_BELOW", "GREATER_THAN", "LESS_THAN",
            "EQUALS", "BREAKS_ABOVE", "BREAKS_BELOW",
        ],
        "timeframes": ["1m", "3m", "5m", "15m", "30m", "60m", "D", "W", "M"],
        "condition_sources": ["INDICATOR", "CANDLE"],
        "condition_logic": ["ALL", "ANY"],
        "stop_loss_modes": [
            "POINTS", "PERCENT", "BUYING_CANDLE_LOW", "PREVIOUS_FRACTAL_LOW",
            "SWING_LOW", "SWING_HIGH_CANDLE_LOW", "PREVIOUS_N_CANDLE_LOW",
        ],
        "trailing_modes": [
            "POINTS", "PERCENT", "EVERY_CANDLE_LOW", "PREVIOUS_CANDLE_LOW",
            "PREVIOUS_FRACTAL_LOW", "SWING_LOW", "SWING_HIGH_CANDLE_LOW", "PREVIOUS_N_CANDLE_LOW",
        ],
        "target_modes": ["POINTS", "PERCENT"],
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
