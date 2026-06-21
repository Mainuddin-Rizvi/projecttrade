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
    for mode in ("BUYING_CANDLE_LOW", "PREVIOUS_FRACTAL_LOW", "SWING_LOW", "PREVIOUS_N_CANDLE_LOW"):
        assert mode in cat["stop_loss_modes"]
    for mode in ("EVERY_CANDLE_LOW", "PREVIOUS_CANDLE_LOW"):
        assert mode in cat["trailing_modes"]
    assert len(cat["timeframes"]) == 9


def test_build_multi_condition_strategy_with_per_action_timeframes(client):
    payload = {
        "name": "Builder Test Strategy", "symbol": "NSE:NIFTY", "capital": 50000,
        "execution_timeframe": "5m", "condition_logic": "ALL",
        "conditions": [
            {"source": "INDICATOR", "indicator": "RSI", "field": "VALUE", "operator": "CROSSES_ABOVE",
             "value": 60, "timeframe": "15m", "parameters": {"length": 14}},
            {"source": "CANDLE", "field": "CLOSE", "operator": "BREAKS_ABOVE", "compare_field": "HIGH", "timeframe": "5m"},
        ],
        "stop_loss": {"mode": "SWING_LOW", "value": 1, "timeframe": "5m", "candle_count": 3},
        "trailing_stop": {"mode": "PREVIOUS_CANDLE_LOW", "value": 1, "timeframe": "1m", "candle_count": 1},
        "target": {"mode": "PERCENT", "value": 20, "trailing_enabled": True, "trail_mode": "PERCENT", "trail_every": 5, "lock_by": 2},
        "apply_price_rounding": True, "auto_start_paper": False,
    }
    r = client.post("/api/strategy-builder", json=payload)
    assert r.status_code == 200, r.text
    sid = r.json()["strategy"]["id"]
    try:
        s = r.json()["strategy"]
        assert s["strategy_type"] == "multi_condition_builder"
        assert len(s["config"]["conditions"]) == 2
        assert s["config"]["conditions"][0]["timeframe"] == "15m"
        assert s["config"]["stop_loss"]["mode"] == "SWING_LOW"
        # advanced config merges per-action timeframes + candle counts
        adv = {"initial_sl_mode": "PREVIOUS_N_CANDLE_LOW", "initial_sl_candle_count": 5,
               "trailing_timeframe": "1m", "target_timeframe": "15m", "apply_price_rounding": True}
        ac = client.patch(f"/api/strategies/{sid}/advanced-config", json=adv)
        assert ac.status_code == 200
        cfg = ac.json()["config"]
        assert cfg["initial_sl_mode"] == "PREVIOUS_N_CANDLE_LOW"
        assert cfg["initial_sl_candle_count"] == 5
        assert cfg["trailing_timeframe"] == "1m"
    finally:
        client.delete(f"/api/strategies/{sid}")
