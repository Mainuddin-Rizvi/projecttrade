"""Execution engine — routes orders through risk checks to a broker adapter.

Decoupled: risk limits and the kill-switch are passed in by the caller (the order
service reads them from the DB-backed risk state), and the broker adapter comes
from the registry rather than being hardcoded. For live orders, the broker AND the
credentials are resolved from the order's own `broker_account_id` — there is no
default/shared identity (see `app/brokers/fyers_sessions.py`).
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.brokers.registry import broker_registry
from app.db import models as m
from app.domain.schemas import Order, OrderRequest, RiskLimits
from app.risk.manager import check_order


class ExecutionEngine:
    async def place_order(
        self,
        request: OrderRequest,
        limits: RiskLimits,
        kill_switch: bool,
        db: Session,
    ) -> Order:
        check_order(request, limits, kill_switch)
        if request.mode.value in {"PAPER", "DRY_RUN"}:
            return await broker_registry.get("paper").place_order(request, db)
        if not request.broker_account_id:
            raise RuntimeError("A live order requires broker_account_id (which account places it)")
        account = db.get(m.BrokerAccountModel, request.broker_account_id)
        if not account:
            raise RuntimeError(f"Broker account '{request.broker_account_id}' not found")
        adapter = broker_registry.get(account.broker)
        return await adapter.place_order(request, db)


execution_engine = ExecutionEngine()
