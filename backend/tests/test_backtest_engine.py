"""Ported verbatim from the legacy suite (import paths only changed).

This is the core business-logic parity guard: it asserts the exact entry,
re-entry, trailing-stop, profit-lock and rounding behaviour the audited results
depend on. If any of these change, the audited P&L numbers would drift.
"""
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from app.backtest.engine import BacktestEngine, OpenTrade
from app.domain.enums import ExecutionMode, StrategyStatus
from app.domain.schemas import Candle, StrategyInstance
from app.strategies.pricing import trade_x_round
from app.strategies.profit_trailing import profit_trail_state


def strategy(**config):
    defaults = {
        "initial_sl_mode": "PERCENT",
        "initial_sl_value": 10,
        "trailing_sl_mode": "POINTS",
        "trailing_sl_every": 1,
        "trailing_sl_by": 1,
        "target_mode": "PERCENT",
        "target_value": 30,
        "profit_trail_mode": "PERCENT",
        "profit_trail_every": 5,
        "profit_lock_mode": "POINTS",
        "profit_lock_by": 1,
        "paper_brokerage_per_order": 20,
        "paper_other_charges_pct": 0.05,
    }
    defaults.update(config)
    return StrategyInstance(
        id="test",
        user_id="test",
        name="Test",
        strategy_type="williams_fractal_breakout",
        broker_account_id="paper",
        symbol="NSE:TEST",
        timeframe="1m",
        mode=ExecutionMode.PAPER,
        status=StrategyStatus.STOPPED,
        capital=50000,
        config=defaults,
    )


class BacktestEngineTests(unittest.TestCase):
    def test_profit_trailing_uses_fixed_steps_above_achieved_target(self):
        profit_lock, next_trigger = profit_trail_state(
            target_price=130,
            highest_price=143,
            trail_mode="PERCENT",
            trail_every=5,
            lock_by=1,
        )
        self.assertEqual(profit_lock, 132)
        self.assertEqual(next_trigger, 149.5)

    def test_new_trailing_stop_is_not_retroactively_hit_on_same_candle(self):
        engine = BacktestEngine()
        item = strategy()
        now = datetime(2026, 6, 10, 9, 15, tzinfo=timezone.utc)
        candle = Candle(
            symbol=item.symbol,
            timeframe="1m",
            open=100,
            high=110,
            low=95,
            close=108,
            start=now,
            end=now + timedelta(minutes=1),
        )
        trade = OpenTrade(
            entry_time=now,
            entry_price=100,
            qty=499,
            initial_sl=90,
            trailing_sl=90,
            highest_price=100,
            target_price=130,
        )
        exit_price, reason = engine._manage(item, candle, trade)
        self.assertIsNone(exit_price)
        self.assertIsNone(reason)
        self.assertEqual(trade.trailing_sl, 100)

    def test_quantity_is_capital_divided_by_entry_rounded_down(self):
        qty = BacktestEngine._quantity_for_capital(strategy(), 50000, 200)
        self.assertEqual(qty, 250)
        self.assertEqual(
            BacktestEngine._quantity_for_capital(strategy(), 50000, 86.95),
            575,
        )

    def test_summary_uses_true_cumulative_pnl_for_fixed_trade_capital(self):
        result = BacktestEngine()._summarize(
            strategy(),
            "2026-06-10",
            "2026-06-10",
            1,
            1,
            [{"pnl": -60000, "capital_after": -10000}],
        )
        self.assertEqual(result["ending_capital"], -10000)
        self.assertEqual(result["net_pnl"], -60000)
        self.assertEqual(result["return_pct"], -120)

    def test_trade_x_rounding_for_candle_low_prices(self):
        self.assertEqual(trade_x_round(100.95), 100)
        self.assertEqual(trade_x_round(100.55), 100)
        self.assertEqual(trade_x_round(100.50), 99)
        self.assertEqual(trade_x_round(100.10), 99)
        self.assertEqual(trade_x_round(100.00), 100)

    def test_structural_trailing_only_moves_up_below_current_price(self):
        engine = BacktestEngine()
        item = strategy(trailing_sl_mode="SWING_LOW")
        now = datetime(2026, 6, 10, 9, 15, tzinfo=timezone.utc)
        trade = OpenTrade(
            entry_time=now,
            entry_price=100,
            qty=499,
            initial_sl=90,
            trailing_sl=90,
            highest_price=110,
            target_price=130,
        )
        engine._update_structural_trailing(
            item,
            trade,
            {"SWING_LOW": 96.75, "SWING_HIGH_CANDLE_LOW": None},
            105,
        )
        self.assertEqual(trade.trailing_sl, 96)

    def test_fractal_reentry_requires_full_candle_below_latest_swing(self):
        engine = BacktestEngine()
        item = strategy()
        start = datetime(2026, 6, 12, 9, 15, tzinfo=timezone.utc)

        def candle(minute, open_, high, low, close):
            candle_start = start + timedelta(minutes=minute)
            return Candle(
                symbol=item.symbol,
                timeframe="1m",
                open=open_,
                high=high,
                low=low,
                close=close,
                start=candle_start,
                end=candle_start + timedelta(minutes=1),
            )

        execution = [
            candle(0, 99, 101, 99, 100),
            candle(1, 100, 100, 89, 90),
            candle(2, 99, 101, 98, 99),
            candle(3, 104, 104, 102, 103),
            candle(4, 104, 106, 104, 105),
            candle(5, 105, 106, 105, 105),
        ]
        events = [
            (execution[0].start, 100),
            (execution[3].start, 105),
        ]

        with patch.object(engine, "_trigger_events", return_value=events), patch.object(
            engine, "_structure_events", return_value=[]
        ):
            trades = engine._simulate(item, [], execution)

        self.assertEqual(len(trades), 2)
        self.assertEqual(trades[0]["entry_price"], 100)
        self.assertEqual(trades[1]["entry_price"], 105)
        self.assertEqual(trades[1]["entry_time"], execution[4].start.isoformat())

    def test_fractal_reset_must_complete_after_new_fractal_confirmation(self):
        engine = BacktestEngine()
        item = strategy()
        start = datetime(2026, 6, 12, 9, 15, tzinfo=timezone.utc)

        def candle(minute, open_, high, low, close):
            candle_start = start + timedelta(minutes=minute)
            return Candle(
                symbol=item.symbol,
                timeframe="1m",
                open=open_,
                high=high,
                low=low,
                close=close,
                start=candle_start,
                end=candle_start + timedelta(minutes=1),
            )

        execution = [
            candle(0, 99, 101, 99, 100),
            candle(1, 100, 100, 89, 90),
            candle(2, 99, 99, 98, 99),
            candle(3, 104, 106, 103, 105),
            candle(4, 104, 104, 103, 104),
            candle(5, 104, 106, 104, 105),
            candle(6, 105, 106, 105, 105),
        ]
        events = [
            (execution[0].start, 100),
            (execution[3].start, 105),
        ]

        with patch.object(engine, "_trigger_events", return_value=events), patch.object(
            engine, "_structure_events", return_value=[]
        ):
            trades = engine._simulate(item, [], execution)

        self.assertEqual(len(trades), 2)
        self.assertEqual(trades[1]["entry_price"], 105)
        self.assertEqual(trades[1]["entry_time"], execution[5].start.isoformat())

    def test_15m_reentry_requires_completed_1m_high_below_same_trigger(self):
        engine = BacktestEngine()
        item = strategy()
        item.strategy_type = "previous_15m_high_break"
        item.timeframe = "15m"
        start = datetime(2026, 6, 12, 9, 30, tzinfo=timezone.utc)

        def candle(minute, open_, high, low, close):
            candle_start = start + timedelta(minutes=minute)
            return Candle(
                symbol=item.symbol,
                timeframe="1m",
                open=open_,
                high=high,
                low=low,
                close=close,
                start=candle_start,
                end=candle_start + timedelta(minutes=1),
            )

        execution = [
            candle(0, 99, 101, 99, 100),
            candle(1, 100, 100, 89, 90),
            candle(2, 99, 99, 98, 99),
            candle(3, 99, 101, 99, 100),
            candle(4, 100, 100, 89, 90),
        ]
        events = [(execution[0].start, 100)]

        with patch.object(engine, "_trigger_events", return_value=events), patch.object(
            engine, "_structure_events", return_value=[]
        ):
            trades = engine._simulate(item, [], execution)

        self.assertEqual(len(trades), 2)
        self.assertEqual([trade["entry_price"] for trade in trades], [100, 100])
        self.assertEqual(trades[1]["entry_time"], execution[3].start.isoformat())


if __name__ == "__main__":
    unittest.main()
