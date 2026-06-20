"""SQLAlchemy ORM models — the PostgreSQL schema.

This replaces the legacy flat-JSON files. Free-form config dicts (strategy config,
telegram config, backtest payloads, credential blobs) are stored as JSONB so the
migration from JSON is lossless. The `id` columns reuse the legacy string ids so
imported references stay intact.
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class UserModel(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    mobile: Mapped[str] = mapped_column(String(40), default="")
    email: Mapped[str] = mapped_column(String(160), default="")
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    broker_accounts: Mapped[list["BrokerAccountModel"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class BrokerAccountModel(Base):
    __tablename__ = "broker_accounts"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    broker: Mapped[str] = mapped_column(String(40), nullable=False)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    paper_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    live_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    connected: Mapped[bool] = mapped_column(Boolean, default=False)
    credentials_configured: Mapped[bool] = mapped_column(Boolean, default=False)
    connection_note: Mapped[str] = mapped_column(Text, default="")
    # Encrypted credential blob (see app/core/security.py). Never returned by the API.
    encrypted_credentials: Mapped[str] = mapped_column(Text, default="")

    user: Mapped[UserModel] = relationship(back_populates="broker_accounts")


class StrategyModel(Base):
    __tablename__ = "strategies"

    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    user_id: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    strategy_type: Mapped[str] = mapped_column(String(60), nullable=False)
    broker_account_id: Mapped[str] = mapped_column(String(64), default="")
    symbol: Mapped[str] = mapped_column(String(120), default="")
    timeframe: Mapped[str] = mapped_column(String(8), default="1m")
    mode: Mapped[str] = mapped_column(String(10), default="PAPER")
    status: Mapped[str] = mapped_column(String(10), default="STOPPED")
    capital: Mapped[float] = mapped_column(Float, default=50000)
    config: Mapped[dict] = mapped_column(JSONB, default=dict)
    is_template: Mapped[bool] = mapped_column(Boolean, default=False)
    template_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class TradeModel(Base):
    __tablename__ = "trades"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(String(64), nullable=False)
    strategy_id: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    symbol: Mapped[str] = mapped_column(String(120), nullable=False)
    entry_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    exit_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    entry_price: Mapped[float] = mapped_column(Float, nullable=False)
    exit_price: Mapped[float] = mapped_column(Float, nullable=False)
    qty: Mapped[int] = mapped_column(Integer, nullable=False)
    pnl: Mapped[float] = mapped_column(Float, nullable=False)
    mode: Mapped[str] = mapped_column(String(10), default="PAPER")
    gross_pnl: Mapped[float | None] = mapped_column(Float, nullable=True)
    charges: Mapped[float] = mapped_column(Float, default=0)
    exit_reason: Mapped[str] = mapped_column(String(40), default="")


class PositionModel(Base):
    __tablename__ = "positions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(String(64), nullable=False)
    strategy_id: Mapped[str] = mapped_column(String(80), nullable=False)
    symbol: Mapped[str] = mapped_column(String(120), nullable=False)
    qty: Mapped[int] = mapped_column(Integer, nullable=False)
    avg_price: Mapped[float] = mapped_column(Float, nullable=False)
    mode: Mapped[str] = mapped_column(String(10), default="PAPER")
    opened_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class RiskLimitsModel(Base):
    """Single-row table holding the global risk configuration + kill switch."""

    __tablename__ = "risk_limits"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    master_live_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    max_daily_loss: Mapped[float] = mapped_column(Float, default=5000)
    max_trades_per_day: Mapped[int] = mapped_column(Integer, default=50)
    max_order_qty: Mapped[int] = mapped_column(Integer, default=1000)
    kill_switch: Mapped[bool] = mapped_column(Boolean, default=False)


class SchedulerConfigModel(Base):
    """Single-row table holding the market-session scheduler configuration."""

    __tablename__ = "scheduler_config"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    start_time: Mapped[str] = mapped_column(String(5), default="09:15")
    stop_time: Mapped[str] = mapped_column(String(5), default="15:30")
    weekdays_only: Mapped[bool] = mapped_column(Boolean, default=True)
    auto_start_paper: Mapped[bool] = mapped_column(Boolean, default=True)
    auto_stop_paper: Mapped[bool] = mapped_column(Boolean, default=True)


class TelegramConfigModel(Base):
    __tablename__ = "telegram_config"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    channel_username: Mapped[str] = mapped_column(String(80), default="smatradingsl11")
    strategy_id: Mapped[str] = mapped_column(String(80), default="")
    capital: Mapped[float] = mapped_column(Float, default=50000)
    auto_execute: Mapped[bool] = mapped_column(Boolean, default=False)
    exit_on_first_target: Mapped[bool] = mapped_column(Boolean, default=True)
    extra: Mapped[dict] = mapped_column(JSONB, default=dict)


class TelegramLogModel(Base):
    __tablename__ = "telegram_logs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, index=True)
    # Full legacy log row kept as JSONB so every column the UI/CSV expects survives.
    payload: Mapped[dict] = mapped_column(JSONB, default=dict)


class BacktestModel(Base):
    __tablename__ = "backtests"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    strategy_id: Mapped[str] = mapped_column(String(80), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    result: Mapped[dict] = mapped_column(JSONB, default=dict)


class DeletedStrategySnapshotModel(Base):
    """Supports Ctrl+Z undo of deleted strategies."""

    __tablename__ = "deleted_strategy_snapshots"

    token: Mapped[str] = mapped_column(String(64), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    strategies: Mapped[list] = mapped_column(JSONB, default=list)


class SymbolCacheModel(Base):
    """Cached broker symbol-master rows for fast search."""

    __tablename__ = "symbols_cache"
    __table_args__ = (UniqueConstraint("broker", "symbol", name="uq_symbol_broker"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    broker: Mapped[str] = mapped_column(String(40), default="fyers", index=True)
    symbol: Mapped[str] = mapped_column(String(160), index=True)
    name: Mapped[str] = mapped_column(String(200), default="")
    segment: Mapped[str] = mapped_column(String(40), default="")
    payload: Mapped[dict] = mapped_column(JSONB, default=dict)
