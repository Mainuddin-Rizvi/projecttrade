"""Telegram trade-command parser — ported verbatim from the legacy module.

`parse_trade_command` is pure (regex only) and is the testable core of the Telegram
Trade Bridge. It classifies free-form channel messages into structured actions
(ENTRY / SETUP / EXIT / PARTIAL_EXIT / UPDATE_SL / UPDATE_TARGETS / TRAIL_BY /
UPDATE_SL_COST[_TARGETS] / UNRECOGNIZED). Free-form chatter that matches nothing
returns UNRECOGNIZED and is ignored by the executor.
"""
from __future__ import annotations

import re


def _number(pattern: str, text: str) -> float | None:
    match = re.search(pattern, text, re.IGNORECASE)
    return float(match.group(1)) if match else None


def parse_trade_command(text: str) -> dict:
    clean = " ".join(text.replace("\n", " ").split())
    upper = clean.upper()
    revised_sl = re.search(
        r"\b(?:REV(?:ISE|ISED)?|CHANGE|SHIFT|MOVE)\s*(?:THE\s*)?SL\s*(?:FROM\s*)?\d+(?:\.\d+)?\s*(?:TO|AT)\s*(\d+(?:\.\d+)?)",
        upper,
    )
    sl_match = re.search(
        r"\b(?:SL|STOP\s*LOSS)\s*(?:@|AT|IS|TO|=|KA|OF)?\s*(\d+(?:\.\d+)?)\s*(%|POINTS?)?",
        upper,
    )
    sl = float(sl_match.group(1)) if sl_match else None
    sl_mode = (
        "PERCENT" if sl_match and sl_match.group(2) == "%"
        else "POINTS" if sl_match and str(sl_match.group(2) or "").startswith("POINT")
        else "PRICE"
    )
    if revised_sl:
        sl = float(revised_sl.group(1))
    near = _number(r"\bNEAR\s*(?:@|AT|=)?\s*(\d+(?:\.\d+)?)", upper)
    below = _number(r"\bBELOW\s*(?:@|AT|=)?\s*(\d+(?:\.\d+)?)", upper)
    above = _number(r"\bABOVE\s*(?:@|AT|=)?\s*(\d+(?:\.\d+)?)", upper)
    range_match = re.search(
        r"\b(?:IN\s+)?RANGE(?:\s+OF)?\s*(\d+(?:\.\d+)?)\s*(?:-|TO)\s*(\d+(?:\.\d+)?)",
        upper,
    )
    range_low = float(range_match.group(1)) if range_match else None
    range_high = float(range_match.group(2)) if range_match else None
    option_match = re.search(r"\b(CE|PE)\s*(\d{4,6})\b|\b(\d{4,6})\s*(CE|PE)\b", upper)
    option_type = ""
    strike = None
    underlying_match = re.search(
        r"\b(NIFTY|BANKNIFTY|FINNIFTY|MIDCPNIFTY|SENSEX|BANKEX)\b",
        upper,
    )
    underlying = underlying_match.group(1) if underlying_match else None
    if option_match:
        option_type = option_match.group(1) or option_match.group(4) or ""
        strike = float(option_match.group(2) or option_match.group(3))
    targets: list[float] = []
    target_mode = "PRICE"
    if re.search(r"\b(?:TARGET|TARKET|TP|TGT)\b", upper):
        target_part = re.split(r"\b(?:TARGETS?|TARKET|TP|TGT)\b", upper, maxsplit=1)[-1]
        target_part = re.sub(r"\b\d+(?:ST|ND|RD|TH)\b", "", target_part)
        targets = [float(value) for value in re.findall(r"\d+(?:\.\d+)?", target_part)]
        target_mode = "PERCENT" if "%" in target_part else (
            "POINTS" if re.search(r"\bPOINTS?\b", target_part) else "PRICE"
        )
        if re.search(r"\b(?:REV(?:ISE|ISED)?|CHANGE|SHIFT|MOVE)\b", upper) and targets:
            targets = [targets[-1]]

    partial_match = re.search(
        r"\bBOOK\s*PROFIT\s*(\d+(?:\.\d+)?)\s*%?"
        r"|\b(?:BOOK|EXIT|SELL)\s*(?:(\d+(?:\.\d+)?)\s*%|HALF\b|PARTIAL\b|SOME\b|PROFIT\b)"
        r"|\bPARTIAL\s+PROFIT\b|\bDOUBLE\s+PAISA\s+NIKALO\b",
        upper,
    )
    if partial_match:
        captured = partial_match.group(1) or partial_match.group(2)
        percent = float(captured) if captured else 50.0
        return {"action": "PARTIAL_EXIT", "percent": min(100.0, max(1.0, percent)), "raw": clean}
    if re.search(r"\b(EXIT|CLOSE|CANCEL|BOOK\s*ALL|SELL\s*ALL|EXIT\s*ALL)\b", upper):
        return {"action": "EXIT", "raw": clean}
    sl_at_cost = bool(
        re.search(
            r"\b(?:SHIFT|MOVE|KEEP|TRAIL)?\s*SL\s*(?:AT|TO)\s*(?:COST|ENTRY|BUY(?:ING)?\s*PRICE)\b|\bCOST\s*(?:TO|AS)\s*SL\b",
            upper,
        )
        or re.search(r"\b(?:FURTHER\s+)?HOLD\s+WITH\s+(?:COST|ENTRY)\s+SL\b", upper)
    )
    if sl_at_cost and targets:
        return {"action": "UPDATE_SL_COST_TARGETS", "targets": targets, "target_mode": target_mode, "raw": clean}
    if sl_at_cost:
        return {"action": "UPDATE_SL_COST", "raw": clean}

    trail_match = re.search(
        r"\b(?:TRSL|TSL|TRAIL(?:ING)?\s*SL)\s*(?:@|AT|IS|TO|=)?\s*(\d+(?:\.\d+)?)",
        upper,
    )
    trail_by_match = re.search(
        r"\b(?:TRAIL(?:ING)?\s*SL|TRSL|TSL)\s*BY\s*(\d+(?:\.\d+)?)",
        upper,
    )
    if trail_by_match:
        return {"action": "TRAIL_BY", "value": float(trail_by_match.group(1)), "raw": clean}
    if trail_match:
        return {"action": "UPDATE_SL", "sl": float(trail_match.group(1)), "raw": clean}

    is_entry = bool(
        re.search(r"\b(BUY|ENTRY|ENTER)\b", upper)
        or (option_type and strike is not None and "CMP" in upper)
    )
    if is_entry:
        return {
            "action": "ENTRY",
            "option_type": option_type,
            "underlying": underlying,
            "strike": strike,
            "entry_hint": near,
            "below": below,
            "above": above,
            "range_low": min(range_low, range_high) if range_match else None,
            "range_high": max(range_low, range_high) if range_match else None,
            "sl": sl,
            "sl_mode": sl_mode,
            "targets": targets,
            "target_mode": target_mode,
            "same_sl": "SAME SL" in upper,
            "at_cmp": "CMP" in upper or all(
                value is None for value in (near, below, above, range_low, range_high)
            ),
            "raw": clean,
        }

    if sl is not None:
        if option_type or strike or near is not None:
            return {
                "action": "SETUP", "option_type": option_type, "underlying": underlying,
                "strike": strike, "entry_hint": near, "sl": sl, "sl_mode": sl_mode,
                "targets": targets, "target_mode": target_mode, "raw": clean,
            }
        if targets:
            return {"action": "SETUP", "sl": sl, "sl_mode": sl_mode, "targets": targets, "target_mode": target_mode, "raw": clean}
        return {
            "action": "UPDATE_SL", "sl": sl, "sl_mode": sl_mode,
            "closing_basis": bool(re.search(r"\bCLOS(?:E|ING)\s+BASIS\b", upper)), "raw": clean,
        }

    if targets:
        return {"action": "UPDATE_TARGETS", "targets": targets, "target_mode": target_mode, "raw": clean}

    return {"action": "UNRECOGNIZED", "raw": clean}
