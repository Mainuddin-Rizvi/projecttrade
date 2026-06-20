"""Execution engine — routes orders through risk checks to a broker adapter.

Decoupled: risk limits and the kill-switch are passed in by the caller (the order
service reads them from the DB-backed risk state), and the broker adapter comes
from the registry rather than being hardcoded.
"""
from __future__ import annotations

from app.brokers.registry import broker_registry
from app.domain.schemas import Order, OrderRequest, RiskLimits
from app.risk.manager import check_order


class ExecutionEngine:
    async def place_order(
        self,
        request: OrderRequest,
        limits: RiskLimits,
        kill_switch: bool,
    ) -> Order:
        check_order(request, limits, kill_switch)
        if request.mode.value in {"PAPER", "DRY_RUN"}:
            return await broker_registry.get("paper").place_order(request)
        raise RuntimeError("Live broker execution is credential-gated and not enabled yet")


execution_engine = ExecutionEngine()
