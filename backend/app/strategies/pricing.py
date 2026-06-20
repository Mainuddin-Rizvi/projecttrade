"""Price rounding helper — ported verbatim from legacy `strategies/pricing.py`.

`trade_x_round` reproduces the broker-style rounding used in the audited backtests.
Do not change without re-validating against the corrected audit totals.
"""
from __future__ import annotations

import math


def trade_x_round(price: float) -> float:
    base = math.floor(price)
    fraction = round(price - base, 8)
    if math.isclose(fraction, 0.0, abs_tol=1e-9):
        return float(base)
    return float(base if fraction >= 0.55 else max(0, base - 1))
