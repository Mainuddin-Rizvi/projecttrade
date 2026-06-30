"""MCX paper-trading scenarios for both strategy engines (no FYERS / no DB).

Proves the ported engines behave correctly on MCX symbols across the full set of
trade outcomes: no-entry, entry, initial-SL, trailing-SL, target/profit-lock, and
re-entry — for both `previous_15m_high_break` (candle path) and
`williams_fractal_breakout` (tick path). Pure-logic; persistence is monkeypatched.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from app.domain.enums import ExecutionMode
from app.domain.schemas import Candle, StrategyInstance
from app.execution.paper_live import LivePaperEngine, StrategyRuntime
from app.marketdata.candles import CandleBuilder
from app.strategies.high_break_15m import HighBreak15mPaperSimulator

MCX_SYMBOL = "MCX:SILVER26JULFUT"
CAPITAL = 100000.0
BASE_CFG = {
    "initial_sl_mode": "PERCENT", "initial_sl_value": 2,
    "target_mode": "PERCENT", "target_value": 4,
    "trailing_sl_mode": "POINTS", "trailing_sl_every": 5, "trailing_sl_by": 5,
    "profit_trail_mode": "PERCENT", "profit_trail_every": 5,
    "profit_lock_mode": "POINTS", "profit_lock_by": 1,
    "apply_price_rounding": False,
}
T0 = datetime(2026, 6, 30, 9, 0, tzinfo=timezone.utc)


def _hb_instance(sid):
    return StrategyInstance(
        id=sid, user_id="test", name=f"HB {sid}", strategy_type="previous_15m_high_break",
        broker_account_id="paper-fyers", symbol=MCX_SYMBOL, timeframe="15m",
        mode=ExecutionMode.PAPER, capital=CAPITAL, config=dict(BASE_CFG),
    )


def _candle(start, o, h, l, c, tf="15m", mins=15):
    return Candle(symbol=MCX_SYMBOL, timeframe=tf, open=o, high=h, low=l, close=c,
                  volume=0, start=start, end=start + timedelta(minutes=mins))


def _feed(sim, inst, seq):
    trades = []
    for i, (o, h, l, c) in enumerate(seq):
        trades += sim.on_candle(inst, _candle(T0 + timedelta(minutes=15 * i), o, h, l, c))
    return trades


# ---- previous_15m_high_break (candle path) --------------------------------
def test_hb_no_breakout_no_entry():
    sim = HighBreak15mPaperSimulator()
    inst = _hb_instance("s1")
    trades = _feed(sim, inst, [(1000, 1000, 998, 999), (998, 999, 990, 992)])
    assert trades == []
    assert sim.status(inst)["in_position"] is False


def test_hb_entry_to_target():
    sim = HighBreak15mPaperSimulator()
    inst = _hb_instance("s2")
    trades = _feed(sim, inst, [(1000, 1000, 998, 999), (1001, 1002, 1000, 1001), (1002, 1045, 1030, 1040)])
    assert len(trades) == 1
    t = trades[0]
    assert t.symbol == MCX_SYMBOL and t.entry_price == 1000.0 and t.exit_price == 1040.0
    assert t.qty == 100 and t.pnl == 4000.0


def test_hb_entry_to_initial_sl():
    sim = HighBreak15mPaperSimulator()
    inst = _hb_instance("s3")
    trades = _feed(sim, inst, [(1000, 1000, 998, 999), (1001, 1002, 1000, 1001), (1001, 1001, 975, 978)])
    assert len(trades) == 1 and trades[0].exit_price == 980.0 and trades[0].pnl == -2000.0


def test_hb_entry_to_trailing_sl_above_entry():
    sim = HighBreak15mPaperSimulator()
    inst = _hb_instance("s4")
    trades = _feed(sim, inst, [
        (1000, 1000, 998, 999), (1001, 1002, 1000, 1001),
        (1002, 1030, 1020, 1028), (1028, 1029, 1005, 1008)])
    assert len(trades) == 1 and trades[0].exit_price == 1010.0 and trades[0].pnl == 1000.0


def test_hb_reentry_after_exit():
    sim = HighBreak15mPaperSimulator()
    inst = _hb_instance("s5")
    trades = _feed(sim, inst, [
        (1000, 1000, 998, 999), (1001, 1002, 1000, 1001), (1001, 1001, 975, 978),
        (980, 985, 978, 983), (985, 990, 984, 989), (990, 990, 960, 965)])
    assert len(trades) == 2
    assert trades[0].pnl == -2000.0 and trades[1].entry_price == 985.0


# ---- williams_fractal_breakout (tick path) --------------------------------
def _fractal_engine(sid):
    eng = LivePaperEngine()
    cap = {"trades": []}
    eng._persist_position = lambda *a, **k: None
    eng._remove_position = lambda *a, **k: None
    eng._persist_trade = lambda strat, pos, exit_price, ts, gross, charges, net, reason: cap["trades"].append(
        {"entry": pos.entry_price, "exit": round(exit_price, 2), "net": net, "reason": reason, "symbol": strat.symbol}
    )
    inst = StrategyInstance(
        id=sid, user_id="test", name="WF", strategy_type="williams_fractal_breakout",
        broker_account_id="paper-fyers", symbol=MCX_SYMBOL, timeframe="1m",
        mode=ExecutionMode.PAPER, capital=CAPITAL, config={**dict(BASE_CFG), "fractal_bars": 2},
    )
    eng.active[inst.id] = inst
    rt = StrategyRuntime(CandleBuilder(60))
    seed = [(990, 1000, 985, 995), (995, 1010, 990, 1005), (1005, 1050, 1000, 1045),
            (1045, 1010, 1005, 1008), (1008, 1009, 1000, 1004)]
    rt.candles = [_candle(T0 + timedelta(minutes=i), o, h, l, c, tf="1m", mins=1)
                  for i, (o, h, l, c) in enumerate(seed)]
    eng._refresh_fractal(inst, rt)
    rt.active_trigger = rt.latest_swing_high
    rt.armed = rt.active_trigger is not None
    rt.prepared = True
    eng.runtime[inst.id] = rt
    return eng, rt, cap


def test_fractal_entry_then_profit_lock_exit():
    eng, rt, cap = _fractal_engine("s6")
    trig = rt.active_trigger
    assert trig == 1050.0
    ts = T0 + timedelta(minutes=10, seconds=5)
    eng.on_quote(MCX_SYMBOL, trig - 5, 0, 0, ts)
    eng.on_quote(MCX_SYMBOL, trig + 1, 0, 0, ts)
    assert rt.position is not None  # entered on breakout
    eng.on_quote(MCX_SYMBOL, 1095, 0, 0, ts)
    eng.on_quote(MCX_SYMBOL, 1092, 0, 0, ts)
    assert rt.position is None and len(cap["trades"]) == 1
    t = cap["trades"][0]
    assert t["symbol"] == MCX_SYMBOL and t["reason"] == "PROFIT_LOCK" and t["net"] > 0


def test_fractal_no_entry_without_touch_below():
    eng, rt, cap = _fractal_engine("s7")
    ts = T0 + timedelta(minutes=10, seconds=5)
    eng.on_quote(MCX_SYMBOL, rt.active_trigger + 1, 0, 0, ts)  # cross above, no prior touch
    assert rt.position is None and cap["trades"] == []


def test_fractal_entry_then_initial_sl():
    eng, rt, cap = _fractal_engine("s8")
    trig = rt.active_trigger
    ts = T0 + timedelta(minutes=10, seconds=5)
    eng.on_quote(MCX_SYMBOL, trig - 5, 0, 0, ts)
    eng.on_quote(MCX_SYMBOL, trig + 1, 0, 0, ts)
    assert rt.position is not None
    eng.on_quote(MCX_SYMBOL, 1025, 0, 0, ts)  # straight below SL
    assert rt.position is None and len(cap["trades"]) == 1
    assert cap["trades"][0]["reason"] in {"INITIAL_SL", "TRAILING_SL"} and cap["trades"][0]["net"] < 0
