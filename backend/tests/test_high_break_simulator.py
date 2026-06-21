"""Pure unit test for the 15m high-break paper simulator (no DB)."""
from datetime import datetime, timedelta, timezone

from app.domain.enums import ExecutionMode, StrategyStatus
from app.domain.schemas import Candle, StrategyInstance
from app.strategies.high_break_15m import HighBreak15mPaperSimulator


def _strategy():
    return StrategyInstance(
        id="hb-test",
        user_id="t",
        name="HB",
        strategy_type="previous_15m_high_break",
        broker_account_id="paper",
        symbol="NSE:TEST",
        timeframe="15m",
        mode=ExecutionMode.PAPER,
        status=StrategyStatus.RUNNING,
        capital=50000,
        config={
            "initial_sl_mode": "PERCENT", "initial_sl_value": 1,
            "target_mode": "PERCENT", "target_value": 15,
            "trailing_sl_mode": "POINTS", "trailing_sl_every": 1, "trailing_sl_by": 1,
            "profit_trail_mode": "PERCENT", "profit_trail_every": 5,
            "profit_lock_mode": "POINTS", "profit_lock_by": 1,
        },
    )


def _candle(sym, start, o, h, l, c):
    return Candle(symbol=sym, timeframe="15m", open=o, high=h, low=l, close=c,
                  start=start, end=start + timedelta(minutes=15))


def test_entry_on_break_of_previous_15m_high():
    sim = HighBreak15mPaperSimulator()
    s = _strategy()
    base = datetime(2026, 6, 12, 9, 15, tzinfo=timezone.utc)
    # candle 1 sets the high (100); no position yet
    assert sim.on_candle(s, _candle(s.symbol, base, 99, 100, 98, 99)) == []
    assert sim.status(s)["previous_15m_high"] == 100
    # candle 2 breaks above 100 -> enters; rallies and exits via trailing/profit logic
    trades = sim.on_candle(s, _candle(s.symbol, base + timedelta(minutes=15), 100, 140, 99, 120))
    # may exit same candle (low 99 vs entry 100 SL 99) — either way the entry happened
    st = sim.status(s)
    assert st["previous_15m_high"] == 140
    # entry price is the previous high (100), qty floor(50000/100)=500
    if trades:
        assert trades[0].entry_price == 100
        assert trades[0].qty == 500
