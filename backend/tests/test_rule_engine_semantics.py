"""Client-spec rule semantics (2026-07 Configure redesign).

Covers the new structured-config behavior added for the client feedback round:
multi-target partial profit booking (% Qty ladder), trailing SL active only up
to the 1st target, signed +/- level buffers (%/Pt/Rnd↑), plain-target exit when
profit trailing is disabled, and the structured-box → flat engine-key sync.
Pure-logic; persistence is monkeypatched (no FYERS / no DB).
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.domain.enums import ExecutionMode
from app.domain.schemas import Candle, StrategyInstance
from app.execution.paper_live import LivePaperEngine, StrategyRuntime
from app.marketdata.candles import CandleBuilder
from app.services.strategy_service import StrategyService

MCX_SYMBOL = "MCX:SILVER26JULFUT"
CAPITAL = 100000.0
T0 = datetime(2026, 6, 30, 9, 0, tzinfo=timezone.utc)

BASE_CFG = {
    "initial_sl_mode": "PERCENT", "initial_sl_value": 2,
    "target_mode": "PERCENT", "target_value": 4,
    "trailing_sl_mode": "POINTS", "trailing_sl_every": 5, "trailing_sl_by": 5,
    "profit_trail_mode": "PERCENT", "profit_trail_every": 5,
    "profit_lock_mode": "POINTS", "profit_lock_by": 1,
    "apply_price_rounding": False,
}


def _target_box(value, qty_pct, buffer=0, buffer_unit="POINTS"):
    return {
        "enabled": True, "mode": "PERCENT", "value": value, "buffer": buffer,
        "buffer_unit": buffer_unit, "order_type": "LIMIT", "qty_pct": qty_pct,
    }


def _candle(start, o, h, l, c):
    return Candle(symbol=MCX_SYMBOL, timeframe="1m", open=o, high=h, low=l, close=c,
                  volume=0, start=start, end=start + timedelta(minutes=1))


def _engine(config):
    eng = LivePaperEngine()
    cap = {"trades": []}
    eng._persist_position = lambda *a, **k: None
    eng._remove_position = lambda *a, **k: None
    eng._persist_trade = (
        lambda strat, pos, exit_price, ts, gross, charges, net, reason, qty=None:
        cap["trades"].append({
            "exit": round(exit_price, 2), "net": net, "reason": reason,
            "charges": charges, "gross": gross,
            "qty": qty if qty is not None else pos.qty,
        })
    )
    inst = StrategyInstance(
        id="sem-1", user_id="test", name="WF", strategy_type="williams_fractal_breakout",
        broker_account_id="paper-fyers", symbol=MCX_SYMBOL, timeframe="1m",
        mode=ExecutionMode.PAPER, capital=CAPITAL,
        config={**BASE_CFG, "fractal_bars": 2, **config},
    )
    eng.active[inst.id] = inst
    rt = StrategyRuntime(CandleBuilder(60))
    seed = [(990, 1000, 985, 995), (995, 1010, 990, 1005), (1005, 1050, 1000, 1045),
            (1045, 1010, 1005, 1008), (1008, 1009, 1000, 1004)]
    rt.candles = [_candle(T0 + timedelta(minutes=i), o, h, l, c) for i, (o, h, l, c) in enumerate(seed)]
    eng._refresh_fractal(inst, rt)
    rt.active_trigger = rt.latest_swing_high
    rt.armed = True
    rt.prepared = True
    eng.runtime[inst.id] = rt
    return eng, rt, cap


def _enter_at_breakout(eng, rt):
    ts = T0 + timedelta(minutes=10, seconds=5)
    eng.on_quote(MCX_SYMBOL, rt.active_trigger - 5, 0, 0, ts)
    eng.on_quote(MCX_SYMBOL, rt.active_trigger + 1, 0, 0, ts)
    assert rt.position is not None
    return ts


# ---- multi-target partial booking ------------------------------------------
def test_partial_booking_books_qty_pct_ladder_and_closes():
    eng, rt, cap = _engine({"targets": [_target_box(2, 50), _target_box(4, 30), _target_box(6, 20)]})
    ts = _enter_at_breakout(eng, rt)
    entry = rt.position.entry_price          # 1051.0
    qty0 = rt.position.qty                   # floor(100000 / 1051) = 95
    assert rt.position.partial_booking is True
    assert [round(p, 2) for p, _ in rt.position.target_levels] == [
        round(entry * 1.02, 2), round(entry * 1.04, 2), round(entry * 1.06, 2)]

    eng.on_quote(MCX_SYMBOL, entry * 1.07, 0, 0, ts)  # blows through all three rungs
    assert rt.position is None
    assert [t["reason"] for t in cap["trades"]] == ["TARGET_1", "TARGET_2", "TARGET_3"]
    assert cap["trades"][0]["qty"] == round(qty0 * 0.5)
    assert cap["trades"][1]["qty"] == round(qty0 * 0.3)
    assert sum(t["qty"] for t in cap["trades"]) == qty0  # last rung takes the remainder
    assert all(t["net"] > 0 for t in cap["trades"])


def test_partial_booking_first_rung_then_profit_lock_protects_rest():
    eng, rt, cap = _engine({"targets": [_target_box(2, 50), _target_box(6, 50)]})
    ts = _enter_at_breakout(eng, rt)
    entry = rt.position.entry_price
    first_target = rt.position.target_levels[0][0]

    eng.on_quote(MCX_SYMBOL, first_target + 1, 0, 0, ts)   # 1st rung books 50%
    assert rt.position is not None and len(cap["trades"]) == 1
    assert cap["trades"][0]["reason"] == "TARGET_1"
    assert rt.position.profit_lock is not None             # profit trailing took over

    eng.on_quote(MCX_SYMBOL, first_target - 2, 0, 0, ts)   # falls back below the lock
    assert rt.position is None and len(cap["trades"]) == 2
    assert cap["trades"][1]["reason"] == "PROFIT_LOCK"
    assert cap["trades"][1]["exit"] >= round(first_target - 2, 2) >= round(entry, 2) - 2


def test_partial_booking_charges_entry_leg_once():
    eng, rt, cap = _engine({"targets": [_target_box(2, 50), _target_box(4, 50)]})
    ts = _enter_at_breakout(eng, rt)
    entry = rt.position.entry_price
    eng.on_quote(MCX_SYMBOL, entry * 1.05, 0, 0, ts)  # both rungs book
    assert [t["reason"] for t in cap["trades"]] == ["TARGET_1", "TARGET_2"]
    t1, t2 = cap["trades"]
    # First closing trade carries entry+exit brokerage (2×20), later ones exit-only (20).
    turnover_fee = lambda t: round((entry + t["exit"]) * t["qty"] * 0.05 / 100, 2)
    assert t1["charges"] == round(40 + turnover_fee(t1), 2)
    assert t2["charges"] == round(20 + turnover_fee(t2), 2)


# ---- trailing SL only up to the 1st target ----------------------------------
def test_trailing_sl_freezes_after_first_target():
    eng, rt, cap = _engine({
        "targets": [_target_box(2, 50), _target_box(20, 50)],
        "trailing_sl_every": 1, "trailing_sl_by": 1,
    })
    ts = _enter_at_breakout(eng, rt)
    pos = rt.position
    first_target = pos.target_levels[0][0]

    eng.on_quote(MCX_SYMBOL, first_target - 1, 0, 0, ts)   # trailing moves before target
    sl_before_target = pos.trailing_sl
    assert sl_before_target > pos.initial_sl

    eng.on_quote(MCX_SYMBOL, first_target + 5, 0, 0, ts)   # 1st target booked
    eng.on_quote(MCX_SYMBOL, first_target + 30, 0, 0, ts)  # big rally afterwards
    assert rt.position is not None
    assert rt.position.trailing_sl == sl_before_target      # frozen at the 1st target


def test_trailing_sl_can_be_disabled():
    eng, rt, cap = _engine({"trailing_sl_enabled": False})
    ts = _enter_at_breakout(eng, rt)
    pos = rt.position
    eng.on_quote(MCX_SYMBOL, pos.entry_price + 20, 0, 0, ts)
    assert pos.trailing_sl == pos.initial_sl


# ---- signed buffers ----------------------------------------------------------
def test_initial_sl_buffer_points_widens_stop():
    eng, rt, cap = _engine({"initial_sl_buffer": -5, "initial_sl_buffer_unit": "POINTS"})
    ts = _enter_at_breakout(eng, rt)
    entry = rt.position.entry_price
    unbuffered = round(entry * 0.98, 2)
    assert rt.position.initial_sl == round(unbuffered - 5, 2)

    eng.on_quote(MCX_SYMBOL, unbuffered - 1, 0, 0, ts)   # inside the buffer: still open
    assert rt.position is not None
    eng.on_quote(MCX_SYMBOL, unbuffered - 6, 0, 0, ts)   # beyond the buffer: stopped
    assert rt.position is None
    assert cap["trades"][0]["reason"] == "INITIAL_SL"


def test_target_buffer_round_up():
    eng, rt, cap = _engine({"targets": [
        {**_target_box(2, 100), "buffer_unit": "ROUND_UP"},
    ]})
    _enter_at_breakout(eng, rt)
    level = rt.position.target_levels[0][0]
    assert level == float(int(level))  # rounded up to a whole number


# ---- profit trailing toggle --------------------------------------------------
def test_plain_target_exit_when_profit_trailing_disabled():
    eng, rt, cap = _engine({"target_trailing_enabled": False})
    ts = _enter_at_breakout(eng, rt)
    target = rt.position.target_price
    eng.on_quote(MCX_SYMBOL, target + 1, 0, 0, ts)
    assert rt.position is None and len(cap["trades"]) == 1
    assert cap["trades"][0]["reason"] == "TARGET"
    assert cap["trades"][0]["exit"] >= round(target, 2)


# ---- structured boxes → flat engine keys --------------------------------------
def test_sync_engine_keys_maps_new_boxes():
    cfg = {
        "stop_loss": {"mode": "PERCENT", "value": 1.5, "buffer": -2, "buffer_unit": "POINTS", "order_type": "MARKET"},
        "trailing_stop": {"enabled": True, "mode": "POINTS", "value": 5, "by": 2, "buffer": 0,
                          "buffer_unit": "POINTS", "order_type": "LIMIT"},
        "targets": [_target_box(2, 50), _target_box(4, 50)],
        "profit_trailing": {"enabled": True, "mode": "PERCENT", "value": 1.5, "by": 1,
                            "buffer": 0.5, "buffer_unit": "PERCENT", "order_type": "MARKET"},
    }
    StrategyService._sync_engine_keys(cfg)
    assert cfg["initial_sl_mode"] == "PERCENT" and cfg["initial_sl_value"] == 1.5
    assert cfg["initial_sl_buffer"] == -2 and cfg["sl_order_type"] == "MARKET"
    assert cfg["trailing_sl_every"] == 5 and cfg["trailing_sl_by"] == 2
    assert cfg["tsl_order_type"] == "LIMIT" and cfg["trailing_sl_enabled"] is True
    assert cfg["target_mode"] == "PERCENT" and cfg["target_value"] == 2
    assert cfg["target_qty_pcts"] == [50, 50]
    assert cfg["target_trailing_enabled"] is True
    assert cfg["profit_trail_mode"] == "PERCENT" and cfg["profit_trail_every"] == 1.5
    assert cfg["profit_lock_by"] == 1
    assert cfg["profit_trail_buffer"] == 0.5 and cfg["profit_trail_buffer_unit"] == "PERCENT"
    assert cfg["profit_order_type"] == "MARKET"


def test_sync_engine_keys_falls_back_to_legacy_profit_lock():
    cfg = {
        "profit_lock": {"mode": "POINTS", "value": 3, "trail_mode": "PERCENT", "trail_every": 7},
        "trailing_target": {"enabled": False},
    }
    StrategyService._sync_engine_keys(cfg)
    assert cfg["profit_lock_by"] == 3 and cfg["profit_trail_every"] == 7
    assert cfg["target_trailing_enabled"] is False
