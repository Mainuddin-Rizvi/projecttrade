"""Repository layer.

Thin data-access objects that map between ORM models and domain DTOs. Services
depend on these instead of touching SQLAlchemy directly, which keeps business
logic loosely coupled from persistence (the legacy code mixed file-I/O straight
into the request handlers).
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import models as m
from app.domain.enums import ExecutionMode, StrategyStatus
from app.domain.schemas import (
    BrokerAccount,
    Position,
    RiskLimits,
    StrategyInstance,
    Trade,
    User,
)


# ---------------------------------------------------------------------------
# Mapping helpers (ORM -> domain DTO)
# ---------------------------------------------------------------------------
def user_to_domain(row: m.UserModel) -> User:
    return User(id=row.id, name=row.name, mobile=row.mobile, email=row.email, active=row.active)


def account_to_domain(row: m.BrokerAccountModel) -> BrokerAccount:
    return BrokerAccount(
        id=row.id,
        user_id=row.user_id,
        broker=row.broker,
        display_name=row.display_name,
        paper_enabled=row.paper_enabled,
        live_enabled=row.live_enabled,
        connected=row.connected,
        credentials_configured=row.credentials_configured,
        connection_note=row.connection_note,
    )


def strategy_to_domain(row: m.StrategyModel) -> StrategyInstance:
    return StrategyInstance(
        id=row.id,
        user_id=row.user_id,
        name=row.name,
        strategy_type=row.strategy_type,
        broker_account_id=row.broker_account_id,
        symbol=row.symbol,
        timeframe=row.timeframe,
        mode=ExecutionMode(row.mode),
        status=StrategyStatus(row.status),
        capital=row.capital,
        config=row.config or {},
        is_template=row.is_template,
        template_id=row.template_id,
        created_at=row.created_at,
    )


def trade_to_domain(row: m.TradeModel) -> Trade:
    return Trade(
        id=row.id,
        user_id=row.user_id,
        strategy_id=row.strategy_id,
        symbol=row.symbol,
        entry_time=row.entry_time,
        exit_time=row.exit_time,
        entry_price=row.entry_price,
        exit_price=row.exit_price,
        qty=row.qty,
        pnl=row.pnl,
        mode=ExecutionMode(row.mode),
        gross_pnl=row.gross_pnl,
        charges=row.charges,
        exit_reason=row.exit_reason,
    )


# ---------------------------------------------------------------------------
# Repositories
# ---------------------------------------------------------------------------
class UserRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list(self) -> list[User]:
        rows = self.db.scalars(select(m.UserModel)).all()
        return [user_to_domain(r) for r in rows]

    def get(self, user_id: str) -> User | None:
        row = self.db.get(m.UserModel, user_id)
        return user_to_domain(row) if row else None

    def upsert(self, user: User) -> User:
        row = self.db.get(m.UserModel, user.id)
        if row is None:
            row = m.UserModel(id=user.id)
            self.db.add(row)
        row.name = user.name
        row.mobile = user.mobile
        row.email = user.email
        row.active = user.active
        self.db.commit()
        return user_to_domain(row)


class BrokerAccountRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list(self) -> list[BrokerAccount]:
        rows = self.db.scalars(select(m.BrokerAccountModel)).all()
        return [account_to_domain(r) for r in rows]

    def get(self, account_id: str) -> BrokerAccount | None:
        row = self.db.get(m.BrokerAccountModel, account_id)
        return account_to_domain(row) if row else None

    def upsert(self, account: BrokerAccount, encrypted_credentials: str | None = None) -> BrokerAccount:
        row = self.db.get(m.BrokerAccountModel, account.id)
        if row is None:
            row = m.BrokerAccountModel(id=account.id)
            self.db.add(row)
        row.user_id = account.user_id
        row.broker = account.broker
        row.display_name = account.display_name
        row.paper_enabled = account.paper_enabled
        row.live_enabled = account.live_enabled
        row.connected = account.connected
        row.credentials_configured = account.credentials_configured
        row.connection_note = account.connection_note
        if encrypted_credentials is not None:
            row.encrypted_credentials = encrypted_credentials
        self.db.commit()
        return account_to_domain(row)


class StrategyRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list(self) -> list[StrategyInstance]:
        rows = self.db.scalars(select(m.StrategyModel)).all()
        return [strategy_to_domain(r) for r in rows]

    def get(self, strategy_id: str) -> StrategyInstance | None:
        row = self.db.get(m.StrategyModel, strategy_id)
        return strategy_to_domain(row) if row else None

    def upsert(self, strategy: StrategyInstance) -> StrategyInstance:
        row = self.db.get(m.StrategyModel, strategy.id)
        if row is None:
            row = m.StrategyModel(id=strategy.id)
            self.db.add(row)
        row.user_id = strategy.user_id
        row.name = strategy.name
        row.strategy_type = strategy.strategy_type
        row.broker_account_id = strategy.broker_account_id
        row.symbol = strategy.symbol
        row.timeframe = strategy.timeframe
        row.mode = strategy.mode.value
        row.status = strategy.status.value
        row.capital = strategy.capital
        row.config = strategy.config
        row.is_template = strategy.is_template
        row.template_id = strategy.template_id
        row.created_at = strategy.created_at
        self.db.commit()
        return strategy_to_domain(row)

    def delete(self, strategy_id: str) -> bool:
        row = self.db.get(m.StrategyModel, strategy_id)
        if row is None:
            return False
        self.db.delete(row)
        self.db.commit()
        return True


class TradeRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list(self) -> list[Trade]:
        rows = self.db.scalars(select(m.TradeModel).order_by(m.TradeModel.entry_time)).all()
        return [trade_to_domain(r) for r in rows]

    def add(self, trade: Trade) -> Trade:
        row = m.TradeModel(
            id=trade.id,
            user_id=trade.user_id,
            strategy_id=trade.strategy_id,
            symbol=trade.symbol,
            entry_time=trade.entry_time,
            exit_time=trade.exit_time,
            entry_price=trade.entry_price,
            exit_price=trade.exit_price,
            qty=trade.qty,
            pnl=trade.pnl,
            mode=trade.mode.value,
            gross_pnl=trade.gross_pnl,
            charges=trade.charges,
            exit_reason=trade.exit_reason,
        )
        self.db.merge(row)
        self.db.commit()
        return trade


class RiskRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def _row(self) -> m.RiskLimitsModel:
        row = self.db.get(m.RiskLimitsModel, 1)
        if row is None:
            row = m.RiskLimitsModel(id=1)
            self.db.add(row)
            self.db.commit()
        return row

    def get_limits(self) -> RiskLimits:
        row = self._row()
        return RiskLimits(
            master_live_enabled=row.master_live_enabled,
            max_daily_loss=row.max_daily_loss,
            max_trades_per_day=row.max_trades_per_day,
            max_order_qty=row.max_order_qty,
        )

    def get_kill_switch(self) -> bool:
        return self._row().kill_switch

    def set_kill_switch(self, value: bool) -> bool:
        row = self._row()
        row.kill_switch = value
        self.db.commit()
        return row.kill_switch

    def update_limits(self, limits: RiskLimits) -> RiskLimits:
        row = self._row()
        row.master_live_enabled = limits.master_live_enabled
        row.max_daily_loss = limits.max_daily_loss
        row.max_trades_per_day = limits.max_trades_per_day
        row.max_order_qty = limits.max_order_qty
        self.db.commit()
        return self.get_limits()


class SchedulerRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get(self) -> m.SchedulerConfigModel:
        row = self.db.get(m.SchedulerConfigModel, 1)
        if row is None:
            row = m.SchedulerConfigModel(id=1)
            self.db.add(row)
            self.db.commit()
        return row

    def update(self, **fields) -> m.SchedulerConfigModel:
        row = self.get()
        for key, value in fields.items():
            setattr(row, key, value)
        self.db.commit()
        return row
