"""Pydantic DTOs — ported verbatim from the legacy `models/schemas.py`.

These define the API request/response contract and the in-memory shapes the
strategy/backtest/execution engines operate on. They are intentionally identical
to the legacy shapes so behaviour and the API contract are preserved bit-for-bit.
"""
from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.domain.enums import ExecutionMode, OrderSide, OrderType, StrategyStatus


class User(BaseModel):
    id: str
    name: str
    mobile: str = ""
    email: str = ""
    active: bool = True


class BrokerAccount(BaseModel):
    id: str
    user_id: str
    broker: str
    display_name: str
    paper_enabled: bool = True
    live_enabled: bool = False
    connected: bool = False
    credentials_configured: bool = False
    connection_note: str = ""


class AccountCreate(BaseModel):
    username: str = Field(min_length=2, max_length=80)
    mobile: str = Field(min_length=7, max_length=20)
    email: str = Field(min_length=5, max_length=120)
    broker: str = Field(min_length=2, max_length=40)
    strategy_id: str
    client_id: str = ""
    api_key: str = ""
    api_secret: str = ""
    redirect_uri: str = ""
    vendor_code: str = ""
    imei: str = ""
    totp_secret: str = ""
    login_id: str = ""
    api_base_url: str = ""
    websocket_url: str = ""


class StrategyInstance(BaseModel):
    id: str
    user_id: str
    name: str
    strategy_type: str
    broker_account_id: str
    symbol: str
    timeframe: str = "1m"
    mode: ExecutionMode = ExecutionMode.PAPER
    status: StrategyStatus = StrategyStatus.STOPPED
    capital: float = 50000
    config: dict = Field(default_factory=dict)
    is_template: bool = False
    template_id: str | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class StrategySymbolUpdate(BaseModel):
    symbol: str
    timeframe: str | None = None
    instrument_name: str | None = None
    expiry: str | None = None
    strike: float | None = None
    option_type: str | None = None
    user_id: str | None = None
    broker_account_id: str | None = None


class StrategyNameUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=80)


class StrategyCapitalUpdate(BaseModel):
    capital: float = Field(gt=0)


class StrategyModeUpdate(BaseModel):
    mode: Literal["PAPER", "LIVE"]


class StrategyConfigUpdate(BaseModel):
    timeframe: Literal["1m", "3m", "5m", "15m", "30m", "60m", "D", "W", "M"]
    capital: float = Field(gt=0)
    initial_sl_mode: Literal["PERCENT", "POINTS", "SWING_LOW", "SWING_HIGH_CANDLE_LOW"]
    initial_sl_value: float = Field(gt=0)
    trailing_sl_mode: Literal["PERCENT", "POINTS", "SWING_LOW", "SWING_HIGH_CANDLE_LOW"]
    trailing_sl_every: float = Field(gt=0)
    trailing_sl_by: float = Field(gt=0)
    target_mode: Literal["PERCENT", "POINTS"]
    target_value: float = Field(gt=0)
    profit_trail_mode: Literal["PERCENT", "POINTS"]
    profit_trail_every: float = Field(gt=0)
    profit_lock_mode: Literal["PERCENT", "POINTS"]
    profit_lock_by: float = Field(gt=0)

    @field_validator(
        "initial_sl_value",
        "trailing_sl_every",
        "trailing_sl_by",
        "target_value",
        "profit_trail_every",
        "profit_lock_by",
    )
    @classmethod
    def reasonable_percentage(cls, value: float) -> float:
        if value > 100000:
            raise ValueError("Value is too large")
        return value


class BacktestRequest(BaseModel):
    strategy_id: str
    symbol: str | None = None
    date_from: str
    date_to: str
    capital: float | None = Field(default=None, gt=0)
    config_overrides: dict = Field(default_factory=dict)


class SchedulerUpdate(BaseModel):
    enabled: bool
    start_time: str = Field(pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d$")
    stop_time: str = Field(pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d$")
    weekdays_only: bool = True
    auto_start_paper: bool = True
    auto_stop_paper: bool = True


class TelegramConfigUpdate(BaseModel):
    enabled: bool = False
    channel_username: str = Field(default="smatradingsl11", min_length=3, max_length=80)
    strategy_id: str = ""
    capital: float = Field(default=50000, gt=0)
    auto_execute: bool = False
    exit_on_first_target: bool = True


StrategyTimeframe = Literal["1m", "3m", "5m", "15m", "30m", "60m", "D", "W", "M"]


class StrategyCondition(BaseModel):
    source: Literal["INDICATOR", "CANDLE"]
    indicator: str = ""
    field: str
    operator: Literal[
        "CROSSES_ABOVE",
        "CROSSES_BELOW",
        "GREATER_THAN",
        "LESS_THAN",
        "EQUALS",
        "BREAKS_ABOVE",
        "BREAKS_BELOW",
    ]
    value: float | None = None
    compare_field: str | None = None
    timeframe: StrategyTimeframe
    parameters: dict = Field(default_factory=dict)


class StopRule(BaseModel):
    mode: Literal[
        "POINTS",
        "PERCENT",
        "BUYING_CANDLE_LOW",
        "PREVIOUS_FRACTAL_LOW",
        "SWING_LOW",
        "SWING_HIGH_CANDLE_LOW",
        "PREVIOUS_N_CANDLE_LOW",
    ]
    value: float = Field(default=1, gt=0)
    timeframe: StrategyTimeframe = "1m"
    candle_count: int = Field(default=1, ge=1, le=100)


class TrailingRule(BaseModel):
    mode: Literal[
        "POINTS",
        "PERCENT",
        "EVERY_CANDLE_LOW",
        "PREVIOUS_CANDLE_LOW",
        "PREVIOUS_FRACTAL_LOW",
        "SWING_LOW",
        "SWING_HIGH_CANDLE_LOW",
        "PREVIOUS_N_CANDLE_LOW",
    ]
    value: float = Field(default=1, gt=0)
    timeframe: StrategyTimeframe = "1m"
    candle_count: int = Field(default=1, ge=1, le=100)


class TargetRule(BaseModel):
    mode: Literal["POINTS", "PERCENT"]
    value: float = Field(gt=0)
    trailing_enabled: bool = False
    trail_mode: Literal["POINTS", "PERCENT"] = "POINTS"
    trail_every: float = Field(default=1, gt=0)
    lock_by: float = Field(default=1, gt=0)


class StrategyBuilderRequest(BaseModel):
    name: str = Field(min_length=3, max_length=80)
    symbol: str = Field(min_length=3)
    capital: float = Field(gt=0)
    execution_timeframe: StrategyTimeframe
    condition_logic: Literal["ALL", "ANY"] = "ALL"
    conditions: list[StrategyCondition] = Field(min_length=1, max_length=5)
    stop_loss: StopRule
    trailing_stop: TrailingRule
    target: TargetRule
    apply_price_rounding: bool = True
    auto_start_paper: bool = False


class Tick(BaseModel):
    symbol: str
    price: float
    volume: float = 0
    timestamp: datetime


class Candle(BaseModel):
    symbol: str
    timeframe: str
    open: float
    high: float
    low: float
    close: float
    volume: float = 0
    start: datetime
    end: datetime


class CandleFeedRequest(BaseModel):
    strategy_id: str
    symbol: str
    open: float
    high: float
    low: float
    close: float
    volume: float = 0
    start: datetime
    end: datetime


class Signal(BaseModel):
    strategy_id: str
    symbol: str
    side: OrderSide
    price: float | None = None
    qty: int
    reason: str
    timestamp: datetime


class OrderRequest(BaseModel):
    user_id: str
    broker_account_id: str
    strategy_id: str
    symbol: str
    side: OrderSide
    qty: int
    order_type: OrderType = OrderType.MARKET
    price: float | None = None
    mode: ExecutionMode = ExecutionMode.PAPER


class Order(BaseModel):
    id: str
    request: OrderRequest
    status: str
    filled_price: float | None = None
    filled_qty: int = 0
    message: str = ""
    created_at: datetime


class Position(BaseModel):
    id: str
    user_id: str
    strategy_id: str
    symbol: str
    qty: int
    avg_price: float
    mode: ExecutionMode
    opened_at: datetime


class Trade(BaseModel):
    id: str
    user_id: str
    strategy_id: str
    symbol: str
    entry_time: datetime
    exit_time: datetime
    entry_price: float
    exit_price: float
    qty: int
    pnl: float
    mode: ExecutionMode
    gross_pnl: float | None = None
    charges: float = 0
    exit_reason: str = ""


class RiskLimits(BaseModel):
    master_live_enabled: bool = False
    max_daily_loss: float = 5000
    max_trades_per_day: int = 50
    max_order_qty: int = 1000
