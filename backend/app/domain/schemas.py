"""Pydantic DTOs — ported verbatim from the legacy `models/schemas.py`.

These define the API request/response contract and the in-memory shapes the
strategy/backtest/execution engines operate on. They are intentionally identical
to the legacy shapes so behaviour and the API contract are preserved bit-for-bit.
"""
from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.domain.enums import ExecutionMode, OrderSide, OrderType, StrategyStatus

StrategyTimeframe = Literal["1m", "3m", "5m", "15m", "30m", "60m", "D", "W", "M"]
# New unit-based timeframe vocabulary used by the redesigned rule editor.
TimeframeUnit = Literal["SEC", "MIN", "DAILY", "WEEKLY", "MONTHLY"]


def timeframe_from_unit(value: float, unit: str) -> str:
    """Map a (value, unit) pair to the canonical timeframe string the engines use."""
    unit = (unit or "MIN").upper()
    n = max(1, int(value or 1))
    if unit == "SEC":
        return f"{n}s"
    if unit == "MIN":
        return f"{n}m"
    if unit == "DAILY":
        return "D"
    if unit == "WEEKLY":
        return "W"
    if unit == "MONTHLY":
        return "M"
    return f"{n}m"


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
    strategy_ids: list[str] = Field(min_length=1)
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


class AccountCredentialsUpdate(BaseModel):
    """Update an existing broker account's (encrypted) API credentials."""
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
    # Trading PIN — enables the FYERS refresh-token flow (fully automatic
    # re-authentication without the interactive login).
    pin: str = ""


class AccountProfileUpdate(BaseModel):
    """Update an existing broker account's profile fields (not credentials).

    Partial update: blank/omitted fields leave the stored value unchanged.
    """
    username: str = ""
    mobile: str = ""
    email: str = ""
    broker: str = ""


class AccountAssignStrategy(BaseModel):
    """Clone one more reusable template onto an existing account."""
    strategy_id: str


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


class RuleBox(BaseModel):
    """Unified rule editor shape used for Stop Loss / Trailing / Target / Profit Trailing.

    `mode` carries the structural option (or PERCENT/POINTS); `basis` is the
    Percent/Fixed value type; the timeframe is value + unit; `round_off` is the
    per-parameter price-rounding (Round-Off) toggle. `buffer` is a signed +/-
    adjustment applied to the computed level (percent, points, or round-up);
    `order_type` is the per-leg Limit/Market choice; `qty_pct` is the portion of
    the position booked at a target. Permissive so every UI option is stored at
    the DB (JSONB) level even if the engine only consumes a subset.
    """

    model_config = ConfigDict(extra="allow")
    enabled: bool = True
    mode: str = "PERCENT"
    value: float = 1
    basis: Literal["PERCENT", "FIXED"] = "PERCENT"
    timeframe_value: float = 1
    timeframe_unit: TimeframeUnit = "MIN"
    candle_count: int = Field(default=1, ge=1, le=100)
    round_off: bool = False
    by: float = 1
    buffer: float = 0
    buffer_unit: Literal["PERCENT", "POINTS", "ROUND_UP"] = "POINTS"
    order_type: Literal["LIMIT", "MARKET"] = "LIMIT"
    qty_pct: float = Field(default=100, ge=0, le=100)


# Backwards-compatible aliases.
StopRule = RuleBox
TrailingRule = RuleBox
TargetRule = RuleBox


class AdvancedStrategyConfig(BaseModel):
    """Permissive, full-coverage config update — stored entirely at the DB (JSONB) level.

    Every field is optional and `extra="allow"` lets the redesigned rule editor send any
    additional UI keys (units, per-parameter round-off, structured rule boxes, multiple
    targets, toggles) which are merged verbatim into the strategy's config. The known
    flat keys below are what the execution/backtest engines read, so the service keeps
    them in sync from the structured payload.
    """

    model_config = ConfigDict(extra="allow")

    # execution
    timeframe: str | None = None
    timeframe_value: float | None = None
    timeframe_unit: TimeframeUnit | None = None
    capital: float | None = Field(default=None, gt=0)
    mode: Literal["PAPER", "LIVE"] | None = None
    entry_order_type: Literal["LIMIT", "MARKET"] | None = None
    fractal_bars: int | None = Field(default=None, ge=1, le=10)
    apply_price_rounding: bool | None = None

    # structured rule boxes (full UI fidelity, stored as-is)
    stop_loss: RuleBox | None = None
    trailing_stop: RuleBox | None = None
    targets: list[RuleBox] | None = None
    # Merged Profit Trailing / Lock (starts after the 1st target). The separate
    # trailing_target / profit_lock boxes remain accepted for compatibility.
    profit_trailing: RuleBox | None = None
    trailing_target: RuleBox | None = None
    profit_lock: RuleBox | None = None

    # flat keys the engines consume (kept in sync from the structured boxes)
    initial_sl_mode: str | None = None
    initial_sl_value: float | None = Field(default=None, ge=0)
    trailing_sl_mode: str | None = None
    trailing_sl_every: float | None = Field(default=None, ge=0)
    trailing_sl_by: float | None = Field(default=None, ge=0)
    target_mode: str | None = None
    target_value: float | None = Field(default=None, ge=0)
    profit_trail_mode: str | None = None
    profit_trail_every: float | None = Field(default=None, ge=0)
    profit_lock_mode: str | None = None
    profit_lock_by: float | None = Field(default=None, ge=0)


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


class StrategyCondition(BaseModel):
    # Permissive so the visual builder can carry extra UI metadata to the DB.
    model_config = ConfigDict(extra="allow")
    source: Literal["INDICATOR", "CANDLE"] = "INDICATOR"
    indicator: str = ""
    field: str = "VALUE"
    operator: str = "CROSSES_ABOVE"
    value: float | None = None
    compare_field: str | None = None
    # value + unit timeframe (e.g. 5 MIN). Legacy string `timeframe` still accepted.
    timeframe: str = "5m"
    timeframe_value: float = 5
    timeframe_unit: TimeframeUnit = "MIN"
    parameters: dict = Field(default_factory=dict)


class StrategyBuilderRequest(BaseModel):
    model_config = ConfigDict(extra="allow")
    name: str = Field(min_length=3, max_length=80)
    symbol: str = Field(min_length=3)
    capital: float = Field(gt=0)
    # Which broker account runs this strategy (multi-account). Empty = default owner.
    broker_account_id: str = ""
    # Execution timeframe as value + unit (canonical string derived server-side).
    execution_timeframe_value: float = 5
    execution_timeframe_unit: TimeframeUnit = "MIN"
    execution_timeframe: str | None = None  # optional legacy override
    mode: Literal["PAPER", "LIVE"] = "PAPER"
    entry_order_type: Literal["LIMIT", "MARKET"] = "LIMIT"
    fractal_bars: int = Field(default=2, ge=1, le=10)
    condition_logic: Literal["ALL", "ANY"] = "ALL"
    conditions: list[StrategyCondition] = Field(min_length=1, max_length=10)
    stop_loss: RuleBox = Field(default_factory=RuleBox)
    trailing_stop: RuleBox = Field(default_factory=RuleBox)
    targets: list[RuleBox] = Field(default_factory=lambda: [RuleBox(value=15)])
    # Merged Profit Trailing / Lock; the old separate boxes are still accepted.
    profit_trailing: RuleBox | None = None
    trailing_target: RuleBox = Field(default_factory=lambda: RuleBox(enabled=False))
    profit_lock: RuleBox = Field(default_factory=lambda: RuleBox(mode="POINTS", basis="FIXED"))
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
