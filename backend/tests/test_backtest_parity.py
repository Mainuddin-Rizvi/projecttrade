"""End-to-end parity test for the full backtest pipeline.

Runs `BacktestEngine.run()` with an injected offline history provider (no FYERS
needed) over a hand-built candle series whose P&L is computable by hand, and
asserts the exact numbers plus the capital-accounting invariants the audit
reports rely on. This guards the run() wiring + summarize math against drift.
"""
import unittest
from datetime import datetime, timedelta, timezone

from app.backtest.engine import BacktestEngine
from app.domain.enums import ExecutionMode, StrategyStatus
from app.domain.schemas import Candle, StrategyInstance


def _candle(symbol, start, o, h, l, c, minutes):
    return Candle(
        symbol=symbol,
        timeframe=f"{minutes}m",
        open=o,
        high=h,
        low=l,
        close=c,
        start=start,
        end=start + timedelta(minutes=minutes),
    )


class BacktestParityTests(unittest.TestCase):
    def setUp(self):
        self.symbol = "NSE:TEST"
        day = datetime(2026, 6, 12, 9, 15, tzinfo=timezone.utc)
        # One 15m signal candle -> trigger = its high (100).
        self.signal = [_candle(self.symbol, day, 99, 100, 98, 100, 15)]
        # Execution: enter at 100 on the breakout candle, hold flat, exit at EOD.
        exec_start = datetime(2026, 6, 12, 9, 30, tzinfo=timezone.utc)
        self.execution = [
            _candle(self.symbol, exec_start, 99, 101, 99, 100, 1),
            _candle(self.symbol, exec_start + timedelta(minutes=1), 100, 100, 100, 100, 1),
        ]

    def _provider(self, symbol, timeframe, date_from, date_to):
        if timeframe == "15m":
            return self.signal
        if timeframe == "5s":
            return []  # force the 1m execution fallback
        if timeframe == "1m":
            return self.execution
        return []

    def _strategy(self):
        return StrategyInstance(
            id="parity",
            user_id="test",
            name="Parity",
            strategy_type="previous_15m_high_break",
            broker_account_id="paper",
            symbol=self.symbol,
            timeframe="15m",
            mode=ExecutionMode.PAPER,
            status=StrategyStatus.STOPPED,
            capital=50000,
            config={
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
            },
        )

    def test_single_trade_pnl_is_exact(self):
        engine = BacktestEngine(history_provider=self._provider)
        result = engine.run(self._strategy(), "2026-06-12", "2026-06-12")

        self.assertEqual(result["total_trades"], 1)
        trade = result["trades"][0]
        self.assertEqual(trade["entry_price"], 100)
        self.assertEqual(trade["exit_price"], 100)
        self.assertEqual(trade["qty"], 500)          # floor(50000 / 100)
        self.assertEqual(trade["gross_pnl"], 0.0)
        self.assertEqual(trade["charges"], 90.0)     # 40 brokerage + 50 (0.05% of 100000 turnover)
        self.assertEqual(trade["pnl"], -90.0)
        self.assertEqual(trade["exit_reason"], "END_OF_DATA")
        self.assertEqual(result["net_pnl"], -90.0)
        self.assertEqual(result["ending_capital"], 49910.0)

    def test_capital_accounting_invariants(self):
        engine = BacktestEngine(history_provider=self._provider)
        result = engine.run(self._strategy(), "2026-06-12", "2026-06-12")

        # ending_capital == starting capital + sum of trade pnls
        self.assertAlmostEqual(
            result["ending_capital"],
            result["capital"] + sum(t["pnl"] for t in result["trades"]),
            places=2,
        )
        # each trade's running capital is consistent
        running = result["capital"]
        for trade in result["trades"]:
            self.assertAlmostEqual(trade["capital_before"], running, places=2)
            running = round(running + trade["pnl"], 2)
            self.assertAlmostEqual(trade["capital_after"], running, places=2)
        self.assertAlmostEqual(result["net_pnl"], running - result["capital"], places=2)


if __name__ == "__main__":
    unittest.main()
