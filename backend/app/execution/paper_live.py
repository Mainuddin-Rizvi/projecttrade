"""Live paper-trading engine — ported from the legacy LivePaperEngine.

The trading logic (entry/trailing/profit-lock/exit) is preserved verbatim. The
only structural changes are decoupling from the legacy global `state`:

* The set of running paper strategies is registered explicitly (register/unregister)
  rather than scanned from a global dict — the StrategyService syncs it on start/stop.
* Completed trades and open positions are persisted to PostgreSQL via short-lived
  sessions (the engine runs on background feed threads with no request session).
* `last_prices` / tick stats live on the engine singleton.

The tick path (`on_quote`) is driven by the FYERS WebSocket feed and is therefore
credential-gated in practice; the candle path (15m high-break simulator) is fully
testable offline via the feed-candle endpoints.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from threading import RLock
from uuid import uuid4

from app.core.db import SessionLocal
from app.core.logging import get_logger
from app.db import models as m
from app.marketdata.candles import CandleBuilder
from app.domain.enums import ExecutionMode
from app.domain.schemas import Candle, StrategyInstance, Tick
from app.strategies.pricing import trade_x_round
from app.strategies.profit_trailing import profit_trail_state

logger = get_logger(__name__)

TIMEFRAME_SECONDS = {
    "1m": 60, "3m": 180, "5m": 300, "15m": 900, "30m": 1800, "60m": 3600,
}


@dataclass
class PaperPosition:
    position_id: str
    symbol: str
    entry_time: datetime
    entry_price: float
    qty: int
    initial_sl: float
    trailing_sl: float
    highest_price: float
    target_price: float
    profit_lock: float | None = None
    next_profit_trigger: float | None = None


@dataclass
class StrategyRuntime:
    candle_builder: CandleBuilder
    reset_builder: CandleBuilder = field(default_factory=lambda: CandleBuilder(60))
    candles: list[Candle] = field(default_factory=list)
    latest_swing_high: float | None = None
    latest_swing_low: float | None = None
    latest_swing_high_candle_low: float | None = None
    active_trigger: float | None = None
    armed: bool = False
    level_touched_below: bool = False
    awaiting_reset: bool = False
    awaiting_next_candle: bool = False
    reset_required_after: datetime | None = None
    position: PaperPosition | None = None
    prepared: bool = False


class LivePaperEngine:
    def __init__(self) -> None:
        self.runtime: dict[str, StrategyRuntime] = {}
        self.active: dict[str, StrategyInstance] = {}
        self.last_prices: dict[str, float] = {}
        self.last_price_times: dict[str, datetime] = {}
        self.lock = RLock()
        self.tick_count = 0
        self.last_tick_time: datetime | None = None
        self.last_error = ""

    # ---- lifecycle / registration ----
    def supported(self, strategy: StrategyInstance) -> bool:
        return (
            strategy.strategy_type in {"williams_fractal_breakout", "previous_15m_high_break"}
            and strategy.timeframe in TIMEFRAME_SECONDS
        )

    def register(self, strategy: StrategyInstance) -> None:
        if not self.supported(strategy):
            return
        with self.lock:
            self.active[strategy.id] = strategy
        self.prepare_strategy(strategy)

    def unregister(self, strategy_id: str) -> None:
        with self.lock:
            self.active.pop(strategy_id, None)
        self.reset_strategy(strategy_id)

    def prepare_strategy(self, strategy: StrategyInstance) -> None:
        if not self.supported(strategy):
            return
        with self.lock:
            runtime = self.runtime.setdefault(
                strategy.id, StrategyRuntime(CandleBuilder(TIMEFRAME_SECONDS[strategy.timeframe]))
            )
            if runtime.prepared:
                return
        try:
            from app.brokers import fyers_sessions
            from app.marketdata.fyers_history import fetch_history

            # Resolve a market-data authorization (the strategy's own connected FYERS
            # account, else any connected one — market data is account-agnostic).
            with SessionLocal() as db:
                auth = fyers_sessions.market_authorization(db, strategy.broker_account_id)

            today = datetime.now(timezone.utc).date()
            start = today - timedelta(days=10)
            candles = fetch_history(
                strategy.symbol, strategy.timeframe, start.isoformat(), today.isoformat(),
                authorization=auth,
            )
            now = datetime.now(timezone.utc)
            candles = [c for c in candles if c.end <= now]
            with self.lock:
                runtime.candles = candles[-500:]
                if strategy.strategy_type == "williams_fractal_breakout":
                    self._refresh_fractal(strategy, runtime)
                    runtime.active_trigger = runtime.latest_swing_high
                elif runtime.candles:
                    runtime.active_trigger = runtime.candles[-1].high
                runtime.armed = runtime.active_trigger is not None
                runtime.prepared = True
                self.last_error = ""
        except Exception as exc:
            # No FYERS token / offline: the strategy stays registered and will warm
            # up lazily once a feed arrives. This is expected without credentials.
            with self.lock:
                runtime.prepared = False
                self.last_error = f"{strategy.name}: history warm-up pending ({exc})"

    # ---- tick path (credential-gated live feed) ----
    def on_quote(self, symbol, ltp, bid, ask, timestamp, volume=0) -> None:
        if ltp <= 0:
            return
        with self.lock:
            self.tick_count += 1
            self.last_tick_time = timestamp
            self.last_prices[symbol] = ltp
            self.last_price_times[symbol] = timestamp
            strategies = [s for s in self.active.values() if s.symbol == symbol and self.supported(s)]
            for strategy in strategies:
                runtime = self.runtime.get(strategy.id)
                if runtime is None:
                    continue
                if not runtime.prepared:
                    # lazy warm-up attempt
                    self.prepare_strategy(strategy)
                tick = Tick(symbol=symbol, price=ltp, volume=volume, timestamp=timestamp)
                closed = runtime.candle_builder.update(tick)
                reset_closed = runtime.reset_builder.update(tick)
                if closed is not None:
                    runtime.candles.append(closed)
                    runtime.candles = runtime.candles[-500:]
                    if strategy.strategy_type == "williams_fractal_breakout":
                        self._refresh_fractal(strategy, runtime)
                        runtime.active_trigger = runtime.latest_swing_high
                    else:
                        runtime.active_trigger = closed.high
                        runtime.level_touched_below = False
                        runtime.awaiting_next_candle = False
                        runtime.awaiting_reset = False
                        runtime.reset_required_after = None
                        if runtime.position is None:
                            runtime.armed = True
                    self._update_structural_trailing(strategy, runtime, ltp)
                if (
                    reset_closed is not None
                    and runtime.awaiting_reset
                    and runtime.active_trigger is not None
                    and runtime.reset_required_after is not None
                    and reset_closed.end > runtime.reset_required_after
                    and reset_closed.high < runtime.active_trigger
                ):
                    runtime.awaiting_reset = False
                    runtime.reset_required_after = None
                    runtime.armed = True
                    runtime.level_touched_below = True
                if runtime.position is None:
                    if runtime.armed and runtime.active_trigger is not None and ltp <= runtime.active_trigger:
                        runtime.level_touched_below = True
                    if (
                        runtime.armed
                        and runtime.active_trigger is not None
                        and runtime.level_touched_below
                        and ltp > runtime.active_trigger
                    ):
                        self._enter(strategy, runtime, ask or ltp, timestamp)
                else:
                    self._manage(strategy, runtime, ltp, bid or ltp, timestamp)

    def _refresh_fractal(self, strategy: StrategyInstance, runtime: StrategyRuntime) -> None:
        bars = int(strategy.config.get("fractal_bars", 2))
        candles = runtime.candles
        if len(candles) < bars * 2 + 1:
            return
        center_index = len(candles) - bars - 1
        candidate = candles[center_index]
        window = candles[center_index - bars:center_index + bars + 1]
        if len(window) == bars * 2 + 1 and candidate.high == max(item.high for item in window):
            if runtime.latest_swing_high != candidate.high:
                runtime.latest_swing_high = candidate.high
                runtime.latest_swing_high_candle_low = candidate.low
                runtime.active_trigger = candidate.high
                runtime.level_touched_below = False
                if runtime.awaiting_reset:
                    runtime.reset_required_after = candles[-1].end
                runtime.armed = not runtime.awaiting_reset
        if len(window) == bars * 2 + 1 and candidate.low == min(item.low for item in window):
            runtime.latest_swing_low = candidate.low

    def _enter(self, strategy, runtime, market_price, timestamp) -> None:
        entry = self._slipped_price(strategy, market_price, buying=True)
        qty = int(strategy.capital // entry)
        if qty <= 0:
            return
        initial_mode = str(strategy.config.get("initial_sl_mode", "PERCENT")).upper()
        structural_sl = self._structural_level(runtime, initial_mode)
        if initial_mode in {"SWING_LOW", "PREVIOUS_FRACTAL_LOW", "SWING_HIGH_CANDLE_LOW"}:
            if structural_sl is None or structural_sl >= entry:
                return
            initial_sl = trade_x_round(structural_sl)
        else:
            sl_distance = self._distance(entry, initial_mode, strategy.config.get("initial_sl_value", 10))
            initial_sl = round(entry - sl_distance, 2)
        target_distance = self._distance(
            entry, strategy.config.get("target_mode", "PERCENT"), strategy.config.get("target_value", 30)
        )
        target = round(entry + target_distance, 2)
        if strategy.config.get("apply_price_rounding", False):
            initial_sl = trade_x_round(initial_sl)
            target = trade_x_round(target)
        position_id = str(uuid4())
        runtime.position = PaperPosition(
            position_id=position_id, symbol=strategy.symbol, entry_time=timestamp, entry_price=entry,
            qty=qty, initial_sl=initial_sl, trailing_sl=initial_sl, highest_price=entry, target_price=target,
        )
        runtime.armed = False
        runtime.level_touched_below = False
        self._persist_position(strategy, runtime.position)

    def _update_structural_trailing(self, strategy, runtime, current_price) -> None:
        position = runtime.position
        if position is None:
            return
        mode = str(strategy.config.get("trailing_sl_mode", "POINTS")).upper()
        level = self._structural_level(runtime, mode)
        if level is None:
            return
        rounded_level = trade_x_round(level)
        if rounded_level >= current_price:
            return
        position.trailing_sl = max(position.trailing_sl, rounded_level)

    def _manage(self, strategy, runtime, ltp, sell_quote, timestamp) -> None:
        position = runtime.position
        if position is None:
            return
        trailing_mode = str(strategy.config.get("trailing_sl_mode", "POINTS")).upper()
        structural_modes = {"SWING_LOW", "PREVIOUS_FRACTAL_LOW", "SWING_HIGH_CANDLE_LOW"}
        trail_every = self._distance(position.entry_price, trailing_mode, strategy.config.get("trailing_sl_every", 1))
        trail_by = self._distance(position.entry_price, strategy.config.get("trailing_sl_mode", "POINTS"), strategy.config.get("trailing_sl_by", 1))
        if ltp > position.highest_price and trailing_mode not in structural_modes:
            steps = int((ltp - position.entry_price) // trail_every) if trail_every > 0 else 0
            position.trailing_sl = max(position.trailing_sl, round(position.initial_sl + steps * trail_by, 2))
            position.highest_price = ltp
        elif ltp > position.highest_price:
            position.highest_price = ltp

        profit_activated_now = position.profit_lock is None and ltp >= position.target_price
        if ltp >= position.target_price:
            lock_by = self._distance(position.entry_price, strategy.config.get("profit_lock_mode", "POINTS"), strategy.config.get("profit_lock_by", 1))
            position.profit_lock, position.next_profit_trigger = profit_trail_state(
                target_price=position.target_price, highest_price=ltp,
                trail_mode=strategy.config.get("profit_trail_mode", "PERCENT"),
                trail_every=float(strategy.config.get("profit_trail_every", 5)), lock_by=lock_by,
            )

        stop_level = max(position.trailing_sl, position.profit_lock or position.trailing_sl)
        if not profit_activated_now and ltp <= stop_level:
            reason = "PROFIT_LOCK" if position.profit_lock is not None else (
                "TRAILING_SL" if position.trailing_sl > position.initial_sl else "INITIAL_SL"
            )
            self._exit(strategy, runtime, sell_quote, timestamp, reason)

    def _exit(self, strategy, runtime, market_price, timestamp, reason) -> None:
        position = runtime.position
        if position is None:
            return
        exit_price = self._slipped_price(strategy, market_price, buying=False)
        gross = round((exit_price - position.entry_price) * position.qty, 2)
        brokerage = float(strategy.config.get("paper_brokerage_per_order", 20)) * 2
        charges_pct = float(strategy.config.get("paper_other_charges_pct", 0.05))
        turnover = (position.entry_price + exit_price) * position.qty
        charges = round(brokerage + turnover * charges_pct / 100, 2)
        net = round(gross - charges, 2)
        self._persist_trade(strategy, position, exit_price, timestamp, gross, charges, net, reason)
        self._remove_position(position.position_id)
        runtime.position = None
        runtime.awaiting_reset = True
        runtime.awaiting_next_candle = False
        runtime.reset_required_after = self._next_minute_boundary(timestamp)
        runtime.armed = False
        runtime.level_touched_below = False

    # ---- persistence (short-lived sessions; engine runs off-request) ----
    def _persist_position(self, strategy, position: PaperPosition) -> None:
        try:
            with SessionLocal() as db:
                db.merge(m.PositionModel(
                    id=position.position_id, user_id=strategy.user_id, strategy_id=strategy.id,
                    symbol=strategy.symbol, qty=position.qty, avg_price=position.entry_price,
                    mode=ExecutionMode.PAPER.value, opened_at=position.entry_time,
                ))
                db.commit()
        except Exception as exc:  # pragma: no cover
            logger.warning("position persist failed: %s", exc)

    def _remove_position(self, position_id: str) -> None:
        try:
            with SessionLocal() as db:
                row = db.get(m.PositionModel, position_id)
                if row:
                    db.delete(row)
                    db.commit()
        except Exception as exc:  # pragma: no cover
            logger.warning("position remove failed: %s", exc)

    def _persist_trade(self, strategy, position, exit_price, timestamp, gross, charges, net, reason) -> None:
        try:
            with SessionLocal() as db:
                db.add(m.TradeModel(
                    id=str(uuid4()), user_id=strategy.user_id, strategy_id=strategy.id, symbol=strategy.symbol,
                    entry_time=position.entry_time, exit_time=timestamp, entry_price=position.entry_price,
                    exit_price=exit_price, qty=position.qty, pnl=net, gross_pnl=gross, charges=charges,
                    exit_reason=reason, mode=ExecutionMode.PAPER.value,
                ))
                db.commit()
        except Exception as exc:  # pragma: no cover
            logger.warning("trade persist failed: %s", exc)

    # ---- helpers ----
    @staticmethod
    def _distance(reference, mode, value) -> float:
        numeric = float(value)
        return reference * numeric / 100 if str(mode).upper() == "PERCENT" else numeric

    @staticmethod
    def _next_minute_boundary(timestamp: datetime) -> datetime:
        minute = timestamp.replace(second=0, microsecond=0)
        if timestamp > minute:
            minute += timedelta(minutes=1)
        return minute

    @staticmethod
    def _structural_level(runtime: StrategyRuntime, mode: str) -> float | None:
        if mode in {"SWING_LOW", "PREVIOUS_FRACTAL_LOW"}:
            return runtime.latest_swing_low
        if mode == "SWING_HIGH_CANDLE_LOW":
            return runtime.latest_swing_high_candle_low
        return None

    @staticmethod
    def _slipped_price(strategy: StrategyInstance, quote: float, buying: bool) -> float:
        bps = float(strategy.config.get("paper_slippage_bps", 0))
        multiplier = 1 + bps / 10000 if buying else 1 - bps / 10000
        return round(quote * multiplier, 2)

    def status(self) -> dict:
        with self.lock:
            return {
                "tick_count": self.tick_count,
                "last_tick_time": self.last_tick_time.isoformat() if self.last_tick_time else None,
                "last_error": self.last_error or None,
                "registered_strategies": list(self.active.keys()),
                "prepared_strategies": [sid for sid, r in self.runtime.items() if r.prepared],
                "open_positions": sum(1 for r in self.runtime.values() if r.position is not None),
            }

    def reset_strategy(self, strategy_id: str) -> bool:
        with self.lock:
            runtime = self.runtime.pop(strategy_id, None)
        # clear any open DB position for this strategy
        try:
            with SessionLocal() as db:
                for row in db.query(m.PositionModel).filter(m.PositionModel.strategy_id == strategy_id).all():
                    db.delete(row)
                db.commit()
        except Exception:  # pragma: no cover
            pass
        return runtime is not None


live_paper_engine = LivePaperEngine()
