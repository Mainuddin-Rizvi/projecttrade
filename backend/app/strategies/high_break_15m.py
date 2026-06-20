from __future__ import annotations

from dataclasses import dataclass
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
                    exit_trade = self._manage_position(instance, candle, active)
                    if exit_trade:
                        trades.append(exit_trade)
                        self.active.pop(key, None)
        else:
            exit_trade = self._manage_position(instance, candle, active)
            if exit_trade:
                trades.append(exit_trade)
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
        initial_sl_distance = self._distance(
            entry_price,
            instance.config.get("initial_sl_mode", "PERCENT"),
            instance.config.get("initial_sl_value", instance.config.get("initial_sl_pct", 10)),
        )
        target_distance = self._distance(
            entry_price,
            instance.config.get("target_mode", "PERCENT"),
            instance.config.get("target_value", instance.config.get("target_pct", 30)),
        )
        initial_sl = round(entry_price - initial_sl_distance, 2)
        target_price = round(entry_price + target_distance, 2)
        if instance.config.get("apply_price_rounding", False):
            initial_sl = trade_x_round(initial_sl)
            target_price = trade_x_round(target_price)
        return ActiveLong(
            entry_time=candle.start,
            entry_price=round(entry_price, 2),
            qty=qty,
            initial_sl=initial_sl,
            trailing_sl=initial_sl,
            highest_price=entry_price,
            target_price=target_price,
        )

    def _manage_position(self, instance: StrategyInstance, candle: Candle, active: ActiveLong) -> Trade | None:
        if candle.low <= active.trailing_sl:
            return self._close_trade(instance, active, candle, active.trailing_sl)

        trail_every = self._distance(
            active.entry_price,
            instance.config.get("trailing_sl_mode", "POINTS"),
            instance.config.get("trailing_sl_every", instance.config.get("sl_trail_every_points", 1)),
        )
        trail_by = self._distance(
            active.entry_price,
            instance.config.get("trailing_sl_mode", "POINTS"),
            instance.config.get("trailing_sl_by", instance.config.get("sl_trail_by_points", 1)),
        )
        profit_trail_mode = instance.config.get("profit_trail_mode", "PERCENT")
        profit_trail_every = float(
            instance.config.get(
                "profit_trail_every",
                instance.config.get("profit_lock_every_pct_above_target", 5),
            )
        )
        lock_by = self._distance(
            active.entry_price,
            instance.config.get("profit_lock_mode", "POINTS"),
            instance.config.get("profit_lock_by", instance.config.get("profit_lock_by_points", 1)),
        )

        if candle.high > active.highest_price:
            move_points = candle.high - active.entry_price
            trail_steps = int(move_points // trail_every) if trail_every > 0 else 0
            trailed_sl = active.initial_sl + trail_steps * trail_by
            next_sl = round(max(active.trailing_sl, trailed_sl), 2)
            active.trailing_sl = trade_x_round(next_sl) if instance.config.get("apply_price_rounding", False) else next_sl
            active.highest_price = candle.high

        if candle.high >= active.target_price:
            active.profit_lock, active.next_profit_lock_trigger = profit_trail_state(
                target_price=active.target_price,
                highest_price=candle.high,
                trail_mode=profit_trail_mode,
                trail_every=profit_trail_every,
                lock_by=lock_by,
            )
            if instance.config.get("apply_price_rounding", False):
                active.profit_lock = trade_x_round(active.profit_lock)
                active.next_profit_lock_trigger = trade_x_round(active.next_profit_lock_trigger)

        if active.profit_lock is not None and candle.low <= active.profit_lock:
            return self._close_trade(instance, active, candle, active.profit_lock)

        if candle.low <= active.trailing_sl:
            return self._close_trade(instance, active, candle, active.trailing_sl)

        return None

    @staticmethod
    def _distance(reference_price: float, mode: str, value: object) -> float:
        numeric = float(value)
        if str(mode).upper() == "PERCENT":
            return reference_price * numeric / 100
        return numeric

    def _close_trade(
        self,
        instance: StrategyInstance,
        active: ActiveLong,
        candle: Candle,
        exit_price: float,
    ) -> Trade:
        exit_price = round(exit_price, 2)
        pnl = round((exit_price - active.entry_price) * active.qty, 2)
        return Trade(
            id=str(uuid4()),
            user_id=instance.user_id,
            strategy_id=instance.id,
            symbol=instance.symbol,
            entry_time=active.entry_time,
            exit_time=candle.end,
            entry_price=active.entry_price,
            exit_price=exit_price,
            qty=active.qty,
            pnl=pnl,
            mode=ExecutionMode.PAPER,
        )


high_break_15m_simulator = HighBreak15mPaperSimulator()
