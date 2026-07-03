"""Backtest engine — ported verbatim from the legacy system.

The simulation/summary math is byte-for-byte identical to preserve the audited
P&L numbers (see tests/test_audit_parity.py). The ONLY structural change is that
the historical-candle source is injected (`history_provider`) instead of being a
hard import, so the engine is testable offline and decoupled from FYERS.
"""
from __future__ import annotations

import math
from copy import deepcopy
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Callable
from uuid import uuid4

from app.marketdata.fyers_history import FyersHistoryError, fetch_history
from app.domain.schemas import Candle, StrategyInstance
from app.strategies.pricing import trade_x_round
from app.strategies.profit_trailing import profit_trail_state

HistoryProvider = Callable[[str, str, str, str], list[Candle]]


@dataclass
class OpenTrade:
    entry_time: object
    entry_price: float
    qty: int
    initial_sl: float
    trailing_sl: float
    highest_price: float
    target_price: float
    profit_lock: float | None = None
    next_profit_trigger: float | None = None


class BacktestEngine:
    def __init__(self, history_provider: HistoryProvider | None = None) -> None:
        self.results: dict[str, dict] = {}
        # Injected so the engine can be tested offline and is decoupled from FYERS.
        self._fetch_history: HistoryProvider = history_provider or fetch_history

    def run(self, strategy: StrategyInstance, date_from: str, date_to: str) -> dict:
        if strategy.strategy_type == "multi_condition_builder":
            raise ValueError(
                "Multi-condition builder backtesting requires the indicator compiler, which is not attached yet."
            )
        start = date.fromisoformat(date_from)
        end = date.fromisoformat(date_to)
        if end < start:
            raise ValueError("End date must be on or after start date")
        if (end - start).days > 730:
            raise ValueError("Maximum backtest range is 730 days")

        instance = deepcopy(strategy)
        signal_candles = self._fetch_history(instance.symbol, instance.timeframe, date_from, date_to)
        if not signal_candles:
            raise ValueError("Fyers returned no historical candles for this symbol and date range")
        execution_resolution = "1m"
        execution_accuracy = (
            "1-minute broker OHLC approximation. Historical tick order is unavailable."
        )
        execution_candles = []
        if (end - start).days <= 30:
            try:
                execution_candles = self._fetch_history(instance.symbol, "5s", date_from, date_to)
                execution_resolution = "5s"
                execution_accuracy = (
                    "FYERS 5-second broker candles. Entry/exit uses the first matching "
                    "5-second candle; tick order inside that candle is unavailable."
                )
            except FyersHistoryError:
                execution_candles = []
        if not execution_candles:
            execution_candles = (
                signal_candles
                if instance.timeframe == "1m"
                else self._fetch_history(instance.symbol, "1m", date_from, date_to)
            )
        if not execution_candles:
            raise ValueError("Fyers returned no 1-minute candles for intrabar execution")

        trades = self._simulate(instance, signal_candles, execution_candles)
        result = self._summarize(
            instance,
            date_from,
            date_to,
            len(signal_candles),
            len(execution_candles),
            trades,
            execution_resolution,
            execution_accuracy,
        )
        self.results[result["backtest_id"]] = result
        return result

    def _simulate(
        self,
        strategy: StrategyInstance,
        signal_candles: list[Candle],
        execution_candles: list[Candle],
    ) -> list[dict]:
        trades: list[dict] = []
        active: OpenTrade | None = None
        events = self._trigger_events(strategy, signal_candles)
        event_index = 0
        trigger: float | None = None
        trigger_version = 0
        armed = False
        level_touched_below = False
        awaiting_reset = False
        reset_required_after = None
        armed_reason = ""
        reset_evidence = None
        reset_events = self._minute_high_events(execution_candles)
        reset_index = 0
        available_capital = float(strategy.capital)
        structure_events = self._structure_events(
            signal_candles,
            int(strategy.config.get("fractal_bars", 2)),
        )
        structure_index = 0
        structural_levels = {
            "SWING_LOW": None,
            "SWING_HIGH_CANDLE_LOW": None,
        }

        for candle in execution_candles:
            while (
                structure_index < len(structure_events)
                and structure_events[structure_index][0] <= candle.start
            ):
                _, mode, value = structure_events[structure_index]
                structural_levels[mode] = value
                structure_index += 1
            while event_index < len(events) and events[event_index][0] <= candle.start:
                event_time, trigger = events[event_index]
                trigger_version += 1
                if strategy.strategy_type == "williams_fractal_breakout":
                    # New confirmed fractal replaces the previous swing high.
                    # When re-entry is waiting for a reset, the new trigger
                    # needs its own later completed 1-minute reset candle.
                    if awaiting_reset:
                        reset_required_after = event_time
                    armed = not awaiting_reset
                    if armed:
                        armed_reason = "FRESH"
                else:
                    # A newly completed 15-minute candle ends the old re-entry
                    # window and creates a fresh-buy trigger.
                    awaiting_reset = False
                    reset_required_after = None
                    armed = True
                    armed_reason = "FRESH"
                level_touched_below = False
                reset_evidence = None
                event_index += 1

            while (
                reset_index < len(reset_events)
                and reset_events[reset_index][0] <= candle.start
            ):
                reset_time, reset_high = reset_events[reset_index]
                if (
                    awaiting_reset
                    and trigger is not None
                    and reset_required_after is not None
                    and reset_time > reset_required_after
                    and reset_high < trigger
                ):
                    awaiting_reset = False
                    reset_required_after = None
                    armed = True
                    armed_reason = "REENTRY"
                    level_touched_below = True
                    reset_evidence = {
                        "start": reset_time - timedelta(minutes=1),
                        "end": reset_time,
                        "high": reset_high,
                    }
                reset_index += 1

            entered_this_bar = False
            if (
                active is None
                and armed
                and trigger is not None
                and candle.low <= trigger
            ):
                level_touched_below = True
            can_enter = (
                active is None
                and armed
                and trigger is not None
                and level_touched_below
            )
            if can_enter and candle.high > trigger:
                entry_price = round(trigger, 2)
                qty = self._quantity_for_capital(
                    strategy,
                    float(strategy.capital),
                    entry_price,
                )
                if qty > 0:
                    active = self._open(
                        strategy,
                        candle,
                        entry_price,
                        qty,
                        structural_levels,
                    )
                    if active is None:
                        continue
                    entered_this_bar = True
                    active_entry_kind = armed_reason or "FRESH"
                    active_reset_evidence = reset_evidence
                    armed = False
                    armed_reason = ""
                    level_touched_below = False
                    reset_evidence = None

            if active is not None:
                self._update_structural_trailing(
                    strategy,
                    active,
                    structural_levels,
                    candle.open,
                )
                # Minute OHLC does not reveal whether the high or low occurred first.
                # Managing exits from the next candle avoids inventing a same-bar stop.
                exit_price, reason = (None, None) if entered_this_bar else self._manage(
                    strategy, candle, active
                )
                if exit_price is not None:
                    gross_pnl = round((exit_price - active.entry_price) * active.qty, 2)
                    charges = self._charges(strategy, active.entry_price, exit_price, active.qty)
                    pnl = round(gross_pnl - charges, 2)
                    capital_before = available_capital
                    available_capital = round(available_capital + pnl, 2)
                    trades.append(
                        {
                            "trade_no": len(trades) + 1,
                            "entry_time": active.entry_time.isoformat(),
                            "exit_time": candle.start.isoformat(),
                            "entry_price": active.entry_price,
                            "exit_price": round(exit_price, 2),
                            "qty": active.qty,
                            "investment": round(active.entry_price * active.qty, 2),
                            "gross_pnl": gross_pnl,
                            "charges": charges,
                            "pnl": pnl,
                            "capital_before": round(capital_before, 2),
                            "capital_after": available_capital,
                            "return_pct": round((exit_price / active.entry_price - 1) * 100, 2),
                            "exit_reason": reason,
                            "entry_kind": active_entry_kind,
                            "reset_1m_start": (
                                active_reset_evidence["start"].isoformat()
                                if active_reset_evidence else ""
                            ),
                            "reset_1m_end": (
                                active_reset_evidence["end"].isoformat()
                                if active_reset_evidence else ""
                            ),
                            "reset_1m_high": (
                                active_reset_evidence["high"]
                                if active_reset_evidence else ""
                            ),
                        }
                    )
                    active = None
                    if strategy.strategy_type == "williams_fractal_breakout":
                        awaiting_reset = True
                        reset_required_after = self._next_minute_boundary(candle.start)
                        armed = False
                        level_touched_below = False
                    else:
                        # Re-entry at the same 15-minute high requires a fully
                        # completed 1-minute candle with high below that level.
                        # A new 15-minute trigger cancels this waiting state.
                        awaiting_reset = True
                        reset_required_after = self._next_minute_boundary(candle.start)
                        armed = False
                        level_touched_below = False

        if active is not None:
            last = execution_candles[-1]
            exit_price = last.close
            gross_pnl = round((exit_price - active.entry_price) * active.qty, 2)
            charges = self._charges(strategy, active.entry_price, exit_price, active.qty)
            pnl = round(gross_pnl - charges, 2)
            capital_before = available_capital
            available_capital = round(available_capital + pnl, 2)
            trades.append(
                {
                    "trade_no": len(trades) + 1,
                    "entry_time": active.entry_time.isoformat(),
                    "exit_time": last.start.isoformat(),
                    "entry_price": active.entry_price,
                    "exit_price": round(exit_price, 2),
                    "qty": active.qty,
                    "investment": round(active.entry_price * active.qty, 2),
                    "gross_pnl": gross_pnl,
                    "charges": charges,
                    "pnl": pnl,
                    "capital_before": round(capital_before, 2),
                    "capital_after": available_capital,
                    "return_pct": round((exit_price / active.entry_price - 1) * 100, 2),
                    "exit_reason": "END_OF_DATA",
                    "entry_kind": active_entry_kind,
                    "reset_1m_start": (
                        active_reset_evidence["start"].isoformat()
                        if active_reset_evidence else ""
                    ),
                    "reset_1m_end": (
                        active_reset_evidence["end"].isoformat()
                        if active_reset_evidence else ""
                    ),
                    "reset_1m_high": (
                        active_reset_evidence["high"]
                        if active_reset_evidence else ""
                    ),
                }
            )
        return trades

    @staticmethod
    def _next_minute_boundary(timestamp):
        minute = timestamp.replace(second=0, microsecond=0)
        if timestamp > minute:
            minute += timedelta(minutes=1)
        return minute

    @staticmethod
    def _minute_high_events(candles: list[Candle]) -> list[tuple[datetime, float]]:
        """Return each completed one-minute candle's end time and high."""
        events: list[tuple[datetime, float]] = []
        bucket_start: datetime | None = None
        bucket_high: float | None = None
        for candle in candles:
            minute_start = candle.start.replace(second=0, microsecond=0)
            if bucket_start is None:
                bucket_start = minute_start
                bucket_high = candle.high
                continue
            if minute_start != bucket_start:
                events.append((bucket_start + timedelta(minutes=1), float(bucket_high)))
                bucket_start = minute_start
                bucket_high = candle.high
            else:
                bucket_high = max(float(bucket_high), candle.high)
        if bucket_start is not None and bucket_high is not None:
            events.append((bucket_start + timedelta(minutes=1), float(bucket_high)))
        return events

    @staticmethod
    def _trigger_events(
        strategy: StrategyInstance,
        candles: list[Candle],
    ) -> list[tuple[object, float]]:
        if strategy.strategy_type != "williams_fractal_breakout":
            return [(candle.end, candle.high) for candle in candles]
        bars = int(strategy.config.get("fractal_bars", 2))
        events: list[tuple[object, float]] = []
        for center in range(bars, len(candles) - bars):
            window = candles[center - bars:center + bars + 1]
            candidate = candles[center]
            if candidate.high == max(item.high for item in window):
                confirmation = candles[center + bars]
                events.append((confirmation.end, candidate.high))
        return events

    @staticmethod
    def _structure_events(
        candles: list[Candle],
        bars: int,
    ) -> list[tuple[object, str, float]]:
        events: list[tuple[object, str, float]] = []
        for center in range(bars, len(candles) - bars):
            window = candles[center - bars:center + bars + 1]
            candidate = candles[center]
            confirmation = candles[center + bars]
            if candidate.low == min(item.low for item in window):
                events.append((confirmation.end, "SWING_LOW", candidate.low))
            if candidate.high == max(item.high for item in window):
                events.append(
                    (confirmation.end, "SWING_HIGH_CANDLE_LOW", candidate.low)
                )
        return sorted(events, key=lambda item: item[0])

    def _open(
        self,
        strategy: StrategyInstance,
        candle: Candle,
        entry: float,
        qty: int,
        structural_levels: dict[str, float | None],
    ) -> OpenTrade | None:
        initial_mode = str(strategy.config.get("initial_sl_mode", "PERCENT")).upper()
        structural_sl = self._structural_level(structural_levels, initial_mode)
        if initial_mode in {"SWING_LOW", "PREVIOUS_FRACTAL_LOW", "SWING_HIGH_CANDLE_LOW"}:
            if structural_sl is None or structural_sl >= entry:
                return None
            initial_sl = trade_x_round(structural_sl)
        else:
            sl_distance = self._distance(
                entry,
                initial_mode,
                strategy.config.get("initial_sl_value", 10),
            )
            initial_sl = round(entry - sl_distance, 2)
        initial_sl = self._apply_buffer(
            initial_sl,
            strategy.config.get("initial_sl_buffer", 0),
            strategy.config.get("initial_sl_buffer_unit", "POINTS"),
        )
        target_distance = self._distance(
            entry,
            strategy.config.get("target_mode", "PERCENT"),
            strategy.config.get("target_value", 30),
        )
        target_price = round(entry + target_distance, 2)
        target_price = self._apply_buffer(
            target_price,
            strategy.config.get("target_buffer", 0),
            strategy.config.get("target_buffer_unit", "POINTS"),
        )
        if strategy.config.get("apply_price_rounding", False):
            initial_sl = trade_x_round(initial_sl)
            target_price = trade_x_round(target_price)
        return OpenTrade(
            entry_time=candle.start,
            entry_price=entry,
            qty=qty,
            initial_sl=initial_sl,
            trailing_sl=initial_sl,
            highest_price=entry,
            target_price=target_price,
        )

    def _update_structural_trailing(
        self,
        strategy: StrategyInstance,
        active: OpenTrade,
        structural_levels: dict[str, float | None],
        current_price: float,
    ) -> None:
        if strategy.config.get("trailing_sl_enabled") is False or active.profit_lock is not None:
            return
        mode = str(strategy.config.get("trailing_sl_mode", "POINTS")).upper()
        level = self._structural_level(structural_levels, mode)
        if level is None:
            return
        rounded_level = trade_x_round(level)
        if rounded_level >= current_price:
            return
        active.trailing_sl = max(active.trailing_sl, rounded_level)

    def _manage(self, strategy: StrategyInstance, candle: Candle, active: OpenTrade) -> tuple[float | None, str | None]:
        stop_level = max(active.trailing_sl, active.profit_lock or active.trailing_sl)
        if candle.low <= stop_level:
            reason = "PROFIT_LOCK" if active.profit_lock is not None else (
                "TRAILING_SL" if active.trailing_sl > active.initial_sl else "STOP_LOSS"
            )
            return min(candle.open, stop_level), reason

        trailing_mode = str(strategy.config.get("trailing_sl_mode", "POINTS")).upper()
        structural_modes = {"SWING_LOW", "PREVIOUS_FRACTAL_LOW", "SWING_HIGH_CANDLE_LOW"}
        trail_every = self._distance(
            active.entry_price,
            trailing_mode,
            strategy.config.get("trailing_sl_every", 1),
        )
        trail_by = self._distance(
            active.entry_price,
            strategy.config.get("trailing_sl_mode", "POINTS"),
            strategy.config.get("trailing_sl_by", 1),
        )
        # Trailing SL moves only until the first target is achieved (profit
        # trailing takes over beyond it) and can be switched off entirely.
        trailing_active = (
            strategy.config.get("trailing_sl_enabled") is not False
            and active.profit_lock is None
        )
        if candle.high > active.highest_price and trailing_mode not in structural_modes and trailing_active:
            steps = int((candle.high - active.entry_price) // trail_every) if trail_every > 0 else 0
            next_sl = round(max(active.trailing_sl, active.initial_sl + steps * trail_by), 2)
            active.trailing_sl = trade_x_round(next_sl) if strategy.config.get("apply_price_rounding", False) else next_sl
            active.highest_price = candle.high
        elif candle.high > active.highest_price:
            active.highest_price = candle.high

        profit_every = float(strategy.config.get("profit_trail_every", 5))
        if candle.high >= active.target_price:
            if strategy.config.get("target_trailing_enabled") is False:
                # Profit trailing switched off: the target is a plain limit exit.
                return max(candle.open, active.target_price), "TARGET"
            lock_by = self._distance(
                active.entry_price,
                strategy.config.get("profit_lock_mode", "POINTS"),
                strategy.config.get("profit_lock_by", 1),
            )
            profit_lock, next_trigger = profit_trail_state(
                active.target_price,
                candle.high,
                strategy.config.get("profit_trail_mode", "PERCENT"),
                profit_every,
                lock_by,
            )
            if profit_lock is not None:
                active.profit_lock = (
                    trade_x_round(profit_lock)
                    if strategy.config.get("apply_price_rounding", False)
                    else profit_lock
                )
                active.next_profit_trigger = next_trigger

        # Historical OHLC does not reveal whether this candle's high occurred
        # before its low. Newly raised stops become active from the next candle.
        return None, None

    def _summarize(
        self,
        strategy: StrategyInstance,
        date_from: str,
        date_to: str,
        signal_candle_count: int,
        execution_candle_count: int,
        trades: list[dict],
        execution_resolution: str = "1m",
        execution_accuracy: str = (
            "1-minute broker OHLC approximation. Historical tick order is unavailable."
        ),
    ) -> dict:
        wins = sum(1 for trade in trades if trade["pnl"] > 0)
        losses = sum(1 for trade in trades if trade["pnl"] < 0)
        ending_capital = trades[-1]["capital_after"] if trades else round(strategy.capital, 2)
        net_pnl = round(ending_capital - strategy.capital, 2)
        gross_profit = round(sum(trade["pnl"] for trade in trades if trade["pnl"] > 0), 2)
        gross_loss = round(abs(sum(trade["pnl"] for trade in trades if trade["pnl"] < 0)), 2)
        equity = strategy.capital
        peak = equity
        max_drawdown = 0.0
        for trade in trades:
            equity = trade["capital_after"]
            peak = max(peak, equity)
            max_drawdown = max(max_drawdown, peak - equity)
        return {
            "backtest_id": str(uuid4()),
            "strategy_id": strategy.id,
            "strategy_name": strategy.name,
            "symbol": strategy.symbol,
            "timeframe": strategy.timeframe,
            "date_from": date_from,
            "date_to": date_to,
            "capital": strategy.capital,
            "candles": signal_candle_count,
            "execution_candles": execution_candle_count,
            "execution_resolution": f"{execution_resolution} broker intrabar",
            "execution_accuracy": execution_accuracy,
            "position_sizing": (
                "Fixed-capital sizing on every trade: floor(configured capital / entry price). "
                "Previous profit or loss does not change the next trade quantity."
            ),
            "rules": {
                "initial_sl": (
                    f"{strategy.config.get('initial_sl_value', 10)} "
                    f"{str(strategy.config.get('initial_sl_mode', 'PERCENT')).upper()}"
                ),
                "trailing_sl": (
                    f"every {strategy.config.get('trailing_sl_every', 1)} "
                    f"{str(strategy.config.get('trailing_sl_mode', 'POINTS')).upper()} "
                    f"move by {strategy.config.get('trailing_sl_by', 1)}"
                ),
                "target": (
                    f"{strategy.config.get('target_value', 30)} "
                    f"{str(strategy.config.get('target_mode', 'PERCENT')).upper()}"
                ),
            },
            "total_trades": len(trades),
            "wins": wins,
            "losses": losses,
            "win_rate": round(wins / len(trades) * 100, 2) if trades else 0,
            "net_pnl": net_pnl,
            "ending_capital": round(ending_capital, 2),
            "return_pct": round((ending_capital / strategy.capital - 1) * 100, 2),
            "max_drawdown": round(max_drawdown, 2),
            "profit_factor": round(gross_profit / gross_loss, 2) if gross_loss else None,
            "trades": trades,
        }

    @staticmethod
    def _distance(reference: float, mode: str, value: object) -> float:
        numeric = float(value)
        return reference * numeric / 100 if str(mode).upper() == "PERCENT" else numeric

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

    @staticmethod
    def _structural_level(
        levels: dict[str, float | None],
        mode: str,
    ) -> float | None:
        if mode in {"SWING_LOW", "PREVIOUS_FRACTAL_LOW"}:
            return levels.get("SWING_LOW")
        if mode == "SWING_HIGH_CANDLE_LOW":
            return levels.get("SWING_HIGH_CANDLE_LOW")
        return None

    @staticmethod
    def _charges(
        strategy: StrategyInstance,
        entry_price: float,
        exit_price: float,
        qty: int,
    ) -> float:
        brokerage = float(strategy.config.get("paper_brokerage_per_order", 20)) * 2
        charges_pct = float(strategy.config.get("paper_other_charges_pct", 0.05))
        turnover = (entry_price + exit_price) * qty
        return round(brokerage + turnover * charges_pct / 100, 2)

    @staticmethod
    def _quantity_for_capital(
        strategy: StrategyInstance,
        available_capital: float,
        entry_price: float,
    ) -> int:
        if available_capital <= 0 or entry_price <= 0:
            return 0
        return int(available_capital // entry_price)


backtest_engine = BacktestEngine()
