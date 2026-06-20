"""Profit-trail/lock math — ported verbatim from legacy `strategies/profit_trailing.py`.

Implements the rule: after target is achieved, every further configured move above
the achieved target moves the profit lock by configured points. Do not change
without re-validating the audit totals.
"""
from __future__ import annotations

import math


def profit_trail_state(
    target_price: float,
    highest_price: float,
    trail_mode: str,
    trail_every: float,
    lock_by: float,
) -> tuple[float | None, float | None]:
    """Calculate fixed profit-trail steps from the achieved target level."""
    if highest_price < target_price:
        return None, None

    step_distance = (
        target_price * float(trail_every) / 100
        if str(trail_mode).upper() == "PERCENT"
        else float(trail_every)
    )
    if step_distance <= 0:
        return round(target_price, 2), None

    completed_steps = math.floor(
        max(0.0, highest_price - target_price) / step_distance + 1e-9
    )
    profit_lock = target_price + completed_steps * float(lock_by)
    next_trigger = target_price + (completed_steps + 1) * step_distance
    return round(profit_lock, 2), round(next_trigger, 8)
