from __future__ import annotations

import math
from dataclasses import dataclass, field
from uuid import uuid4

from app.domain.enums import ExecutionMode
from app.domain.schemas import Candle, StrategyInstance, Trade
from app.strategies.pricing import trade_x_round
from app.strategies.profit_trailing import profit_trail_state


@dataclass
class ActiveLong:
    entry_time: object
    entry_price: float
    qty: int
    initial_sl: float
    trailing_sl: float
    highest_price: float
    target_price: float
    profit_lock: float | None = None
    next_profit_lock_trigger: float | None = None
    # Multi-target partial booking (structured `targets` boxes only).
    initial_qty: int = 0
    target_levels: list[tuple[float, float]] = field(default_factory=list)
    next_target_idx: int = 0
    partial_booking: bool = False


class HighBreak15mPaperSimulator:
    strategy_type = "previous_15m_high_break"

    def __init__(self) -> None:
        self.previous_high: dict[str, float] = {}
        self.active: dict[str, ActiveLong] = {}

    def on_candle(self, instance: StrategyInstance, candle: Candle) -> list[Trade]:
        key = instance.id
        trades: list[Trade] = []
        active = self.active.get(key)

        if active is None:
            trigger = self.previous_high.get(key)
            if trigger is not None and candle.high > trigger:
                qty = int(instance.capital // trigger)
                if qty > 0:
                    active = self._open_position(instance, candle, trigger, qty)
                    self.active[key] = active
                    trades.extend(self._manage_position(instance, candle, active))
                    if active.qty <= 0:
                        self.active.pop(key, None)
        else:
            trades.extend(self._manage_position(instance, candle, active))
            if active.qty <= 0:
                self.active.pop(key, None)

        # The next entry trigger is always the latest closed 15-minute candle high.
        self.previous_high[key] = candle.high
        return trades

    def status(self, instance: StrategyInstance) -> dict:
        key = instance.id
        active = self.active.get(key)
        return {
            "strategy_id": key,
            "strategy_type": self.strategy_type,
            "previous_15m_high": self.previous_high.get(key),
            "in_position": active is not None,
            "entry_price": active.entry_price if active else None,
            "qty": active.qty if active else None,
            "trailing_sl": active.trailing_sl if active else None,
            "target_price": active.target_price if active else None,
            "profit_lock": active.profit_lock if active else None,
        }

    def _open_position(self, instance: StrategyInstance, candle: Candle, entry_price: float, qty: int) -> ActiveLong:
        cfg = instance.config
        apply_rounding = cfg.get("apply_price_rounding", False)
        initial_sl_distance = self._distance(
            entry_price,
            cfg.get("initial_sl_mode", "PERCENT"),
            cfg.get("initial_sl_value", cfg.get("initial_sl_pct", 10)),
        )
        initial_sl = round(entry_price - initial_sl_distance, 2)
        initial_sl = self._apply_buffer(
            initial_sl, cfg.get("initial_sl_buffer", 0), cfg.get("initial_sl_buffer_unit", "POINTS")
        )
        if apply_rounding:
            initial_sl = trade_x_round(initial_sl)

        # Target ladder from the structured boxes (partial booking) or the
        # legacy flat keys (single target, profit-trailing semantics preserved).
        levels: list[tuple[float, float]] = []
        boxes = cfg.get("targets")
        if isinstance(boxes, list) and any(isinstance(b, dict) for b in boxes):
            for box in boxes:
                if not isinstance(box, dict) or box.get("enabled") is False:
                    continue
                mode = str(box.get("mode", "PERCENT")).upper()
                dist_mode = mode if mode in {"PERCENT", "POINTS"} else "PERCENT"
                level = round(entry_price + self._distance(entry_price, dist_mode, box.get("value", 15)), 2)
                level = self._apply_buffer(level, box.get("buffer", 0), box.get("buffer_unit", "POINTS"))
                if apply_rounding or box.get("round_off"):
                    level = trade_x_round(level)
                levels.append((level, float(box.get("qty_pct", 100))))
        if levels:
            levels.sort(key=lambda item: item[0])
            partial = len(levels) > 1 or levels[0][1] < 100
            target_price = levels[0][0]
        else:
            target_distance = self._distance(
                entry_price,
                cfg.get("target_mode", "PERCENT"),
                cfg.get("target_value", cfg.get("target_pct", 30)),
            )
            target_price = round(entry_price + target_distance, 2)
            target_price = self._apply_buffer(
                target_price, cfg.get("target_buffer", 0), cfg.get("target_buffer_unit", "POINTS")
            )
            if apply_rounding:
                target_price = trade_x_round(target_price)
            levels = [(target_price, 100.0)]
            partial = False
        return ActiveLong(
            entry_time=candle.start,
            entry_price=round(entry_price, 2),
            qty=qty,
            initial_sl=initial_sl,
            trailing_sl=initial_sl,
            highest_price=entry_price,
            target_price=target_price,
            initial_qty=qty,
            target_levels=levels,
            partial_booking=partial,
        )

    def _manage_position(self, instance: StrategyInstance, candle: Candle, active: ActiveLong) -> list[Trade]:
        cfg = instance.config
        trades: list[Trade] = []
        if candle.low <= active.trailing_sl:
            trades.append(self._close_trade(instance, active, candle, active.trailing_sl, active.qty))
            active.qty = 0
            return trades

        # Partial profit booking on the structured target ladder (new editor).
        # Booked BEFORE the trailing update so reaching the 1st target freezes
        # the trailing SL instead of stepping past it.
        if active.partial_booking:
            total_pct = sum(pct for _, pct in active.target_levels)
            while active.next_target_idx < len(active.target_levels):
                level, qty_pct = active.target_levels[active.next_target_idx]
                if candle.high < level:
                    break
                last = active.next_target_idx == len(active.target_levels) - 1
                if last and total_pct >= 99.99:
                    book_qty = active.qty
                else:
                    book_qty = min(active.qty, int(round(active.initial_qty * qty_pct / 100)))
                active.next_target_idx += 1
                if book_qty <= 0:
                    continue
                trades.append(
                    self._close_trade(instance, active, candle, level, book_qty,
                                      reason=f"TARGET_{active.next_target_idx}")
                )
                active.qty -= book_qty
                if active.qty <= 0:
                    return trades

        trail_every = self._distance(
            active.entry_price,
            cfg.get("trailing_sl_mode", "POINTS"),
            cfg.get("trailing_sl_every", cfg.get("sl_trail_every_points", 1)),
        )
        trail_by = self._distance(
            active.entry_price,
            cfg.get("trailing_sl_mode", "POINTS"),
            cfg.get("trailing_sl_by", cfg.get("sl_trail_by_points", 1)),
        )
        profit_trail_mode = cfg.get("profit_trail_mode", "PERCENT")
        profit_trail_every = float(
            cfg.get("profit_trail_every", cfg.get("profit_lock_every_pct_above_target", 5))
        )
        lock_by = self._distance(
            active.entry_price,
            cfg.get("profit_lock_mode", "POINTS"),
            cfg.get("profit_lock_by", cfg.get("profit_lock_by_points", 1)),
        )

        # Trailing SL moves only until the 1st target is achieved (profit
        # trailing takes over) and can be switched off entirely.
        trailing_active = (
            cfg.get("trailing_sl_enabled") is not False
            and active.profit_lock is None
            and active.next_target_idx == 0
        )
        if candle.high > active.highest_price:
            if trailing_active:
                move_points = candle.high - active.entry_price
                trail_steps = int(move_points // trail_every) if trail_every > 0 else 0
                trailed_sl = active.initial_sl + trail_steps * trail_by
                trailed_sl = self._apply_buffer(
                    trailed_sl, cfg.get("trailing_sl_buffer", 0), cfg.get("trailing_sl_buffer_unit", "POINTS")
                )
                next_sl = round(max(active.trailing_sl, trailed_sl), 2)
                active.trailing_sl = trade_x_round(next_sl) if cfg.get("apply_price_rounding", False) else next_sl
            active.highest_price = candle.high

        trailing_enabled = cfg.get("target_trailing_enabled", True) is not False
        if candle.high >= active.target_price:
            if not trailing_enabled:
                if not active.partial_booking:
                    # Profit trailing switched off: the (single) target is a plain exit.
                    trades.append(self._close_trade(
                        instance, active, candle, max(candle.open, active.target_price),
                        active.qty, reason="TARGET",
                    ))
                    active.qty = 0
                    return trades
            else:
                active.profit_lock, active.next_profit_lock_trigger = profit_trail_state(
                    target_price=active.target_price,
                    highest_price=candle.high,
                    trail_mode=profit_trail_mode,
                    trail_every=profit_trail_every,
                    lock_by=lock_by,
                )
                if active.profit_lock is not None:
                    active.profit_lock = self._apply_buffer(
                        active.profit_lock, cfg.get("profit_trail_buffer", 0),
                        cfg.get("profit_trail_buffer_unit", "POINTS"),
                    )
                if cfg.get("apply_price_rounding", False):
                    active.profit_lock = trade_x_round(active.profit_lock)
                    active.next_profit_lock_trigger = trade_x_round(active.next_profit_lock_trigger)

        if active.profit_lock is not None and candle.low <= active.profit_lock:
            trades.append(self._close_trade(instance, active, candle, active.profit_lock, active.qty))
            active.qty = 0
            return trades

        if candle.low <= active.trailing_sl:
            trades.append(self._close_trade(instance, active, candle, active.trailing_sl, active.qty))
            active.qty = 0
            return trades

        return trades

    @staticmethod
    def _distance(reference_price: float, mode: str, value: object) -> float:
        numeric = float(value)
        if str(mode).upper() == "PERCENT":
            return reference_price * numeric / 100
        return numeric

    @staticmethod
    def _apply_buffer(level: float, buffer: object, unit: object) -> float:
        """Signed +/- buffer on a computed level: percent of the level, absolute
        points, or round the level UP to the next integer (Rnd↑)."""
        unit_name = str(unit or "POINTS").upper()
        if unit_name == "ROUND_UP":
            return float(math.ceil(level))
        numeric = float(buffer or 0)
        if numeric == 0:
            return level
        if unit_name == "PERCENT":
            return round(level * (1 + numeric / 100), 2)
        return round(level + numeric, 2)

    def _close_trade(
        self,
        instance: StrategyInstance,
        active: ActiveLong,
        candle: Candle,
        exit_price: float,
        qty: int,
        reason: str = "",
    ) -> Trade:
        exit_price = round(exit_price, 2)
        pnl = round((exit_price - active.entry_price) * qty, 2)
        return Trade(
            id=str(uuid4()),
            user_id=instance.user_id,
            strategy_id=instance.id,
            symbol=instance.symbol,
            entry_time=active.entry_time,
            exit_time=candle.end,
            entry_price=active.entry_price,
            exit_price=exit_price,
            qty=qty,
            pnl=pnl,
            mode=ExecutionMode.PAPER,
            exit_reason=reason,
        )


high_break_15m_simulator = HighBreak15mPaperSimulator()
