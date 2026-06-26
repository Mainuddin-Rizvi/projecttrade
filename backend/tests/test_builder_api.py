"""Strategy Builder + advanced-config API tests (need PostgreSQL; skip otherwise)."""
from __future__ import annotations

import pytest
from sqlalchemy import text

from app.core.db import engine


def _db_available() -> bool:
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


pytestmark = pytest.mark.skipif(not _db_available(), reason="PostgreSQL not reachable")


@pytest.fixture()
def client():
    from fastapi.testclient import TestClient
    from app.main import app

    with TestClient(app) as c:
        yield c


def test_catalog_exposes_full_option_set(client):
    cat = client.get("/api/strategy-builder/catalog").json()
    assert len(cat["indicators"]) >= 9
    indicator_ids = {i["id"] for i in cat["indicators"]}
    assert "VOLUME" in indicator_ids  # volume-based indicator (item 14)
    sl_ids = {m["id"] for m in cat["stop_loss_modes"]}
    for mode in ("BUYING_CANDLE_LOW", "PREVIOUS_FRACTAL_LOW", "SWING_LOW",
                 "SWING_HIGH_CANDLE_LOW", "PREVIOUS_N_CANDLE_LOW"):
        assert mode in sl_ids
    # Trailing mirrors Stop Loss exactly (item 6).
    assert {m["id"] for m in cat["trailing_modes"]} == sl_ids
    target_ids = {m["id"] for m in cat["target_modes"]}
    assert "PREVIOUS_FRACTAL_HIGH" in target_ids and "PREVIOUS_SWING_HIGH" in target_ids
    assert "RECENT_SWING_LOW" in {m["id"] for m in cat["profit_lock_modes"]}
    assert cat["timeframe_units"] == ["SEC", "MIN", "DAILY", "WEEKLY", "MONTHLY"]
    assert "MCX" in cat["exchanges"]
    assert cat["execution_modes"] == ["PAPER", "LIVE"]


def test_build_with_units_multitarget_and_live_mode(client):
    payload = {
        "name": "Builder Test Strategy", "symbol": "NSE:NIFTY", "capital": 50000,
        "execution_timeframe_value": 5, "execution_timeframe_unit": "MIN",
        "mode": "PAPER", "condition_logic": "ALL",
        "conditions": [
            {"source": "INDICATOR", "indicator": "VOLUME", "field": "VALUE",
             "operator": "GREATER_THAN", "value": 1000, "timeframe_value": 5, "timeframe_unit": "MIN"},
        ],
        "stop_loss": {"mode": "SWING_LOW", "value": 1, "basis": "PERCENT",
                      "timeframe_value": 5, "timeframe_unit": "MIN", "round_off": True},
        "trailing_stop": {"enabled": True, "mode": "SWING_LOW", "value": 1, "by": 1, "round_off": True},
        "targets": [
            {"mode": "PERCENT", "value": 15, "round_off": True},
            {"mode": "PREVIOUS_SWING_HIGH", "value": 0, "round_off": True},
        ],
        "trailing_target": {"enabled": True, "mode": "PERCENT", "value": 5},
        "profit_lock": {"mode": "RECENT_SWING_LOW", "value": 1, "trail_mode": "PERCENT", "trail_every": 5},
        "apply_price_rounding": True, "auto_start_paper": False,
    }
    r = client.post("/api/strategy-builder", json=payload)
    assert r.status_code == 200, r.text
    sid = r.json()["strategy"]["id"]
    try:
        s = r.json()["strategy"]
        cfg = s["config"]
        assert s["strategy_type"] == "multi_condition_builder"
        assert s["timeframe"] == "5m"  # derived from 5 + MIN
        assert len(cfg["targets"]) == 2  # multiple targets (item 5)
        assert cfg["trailing_target"]["enabled"] is True  # trailing target toggle (item 8)
        # engine flat keys derived from the structured boxes
        assert cfg["initial_sl_mode"] == "SWING_LOW"
        assert cfg["target_mode"] == "PERCENT" and cfg["target_value"] == 15
        assert cfg["profit_lock_mode"] == "RECENT_SWING_LOW"
        # advanced-config switches to LIVE and updates the SL box
        ac = client.patch(f"/api/strategies/{sid}/advanced-config", json={
            "mode": "LIVE", "timeframe_value": 15, "timeframe_unit": "MIN",
            "stop_loss": {"mode": "PERCENT", "value": 2, "basis": "PERCENT", "round_off": True},
        })
        assert ac.status_code == 200
        assert ac.json()["mode"] == "LIVE"
        assert ac.json()["timeframe"] == "15m"
        assert ac.json()["config"]["initial_sl_value"] == 2
    finally:
        client.delete(f"/api/strategies/{sid}")
