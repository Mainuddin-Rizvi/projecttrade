"""Risk checks — decoupled from global state.

The legacy version read a module-level singleton `state`. This version takes the
limits and kill-switch explicitly, so it is pure and testable and the caller
controls where risk state comes from (DB-backed risk service).
"""
from __future__ import annotations

from app.domain.enums import ExecutionMode
from app.domain.schemas import OrderRequest, RiskLimits


class RiskRejected(Exception):
    pass


def check_order(request: OrderRequest, limits: RiskLimits, kill_switch: bool) -> None:
    if kill_switch:
        raise RiskRejected("Master kill switch is ON")

    if request.mode == ExecutionMode.LIVE and not limits.master_live_enabled:
        raise RiskRejected("Live trading is disabled by master risk setting")

    if request.qty <= 0:
        raise RiskRejected("Order quantity must be positive")

    if request.qty > limits.max_order_qty:
        raise RiskRejected(f"Order quantity {request.qty} exceeds max {limits.max_order_qty}")
