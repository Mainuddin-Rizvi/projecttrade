"""Strategy lifecycle API test (needs a reachable PostgreSQL).

Skips automatically when no database is available (e.g. pure unit-test runs), so
it never blocks the engine/parity suite. Creates its own template + deployment
and cleans up, so it does not depend on imported data.
"""
from __future__ import annotations

import uuid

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


def _make_template(client) -> str:
    tid = f"itest-template-{uuid.uuid4().hex[:8]}"
    payload = {
        "id": tid,
        "user_id": "operator",
        "name": "ITest Template",
        "strategy_type": "williams_fractal_breakout",
        "broker_account_id": "paper-fyers",
        "symbol": "",
        "timeframe": "1m",
        "mode": "PAPER",
        "status": "STOPPED",
        "capital": 50000,
        "config": {"fractal_bars": 2},
        "is_template": True,
        "template_id": tid,
    }
    r = client.post("/api/strategies", json=payload)
    assert r.status_code == 200, r.text
    return tid


def test_full_strategy_lifecycle(client):
    tid = _make_template(client)
    try:
        # templates cannot be started directly
        assert client.post(f"/api/strategies/{tid}/start").status_code == 409

        # clone onto an instrument
        r = client.post(
            f"/api/strategies/{tid}/clone",
            json={"symbol": "NSE:ITEST", "instrument_name": "ITEST 100 CE",
                  "expiry": "2026-07-31", "strike": 100, "option_type": "CE"},
        )
        assert r.status_code == 200, r.text
        sid = r.json()["id"]
        assert r.json()["is_template"] is False

        assert client.patch(f"/api/strategies/{sid}/name", json={"name": "ITest Deploy"}).status_code == 200
        assert client.patch(f"/api/strategies/{sid}/capital", json={"capital": 100000}).status_code == 200

        # start, then mode-change must be rejected while running
        assert client.post(f"/api/strategies/{sid}/start").json()["status"] == "RUNNING"
        assert client.patch(f"/api/strategies/{sid}/mode", json={"mode": "LIVE"}).status_code == 409
        assert client.post(f"/api/strategies/{sid}/stop").status_code == 200

        # duplicate deployment on same symbol is rejected
        dup = client.post(f"/api/strategies/{tid}/clone", json={"symbol": "NSE:ITEST"})
        assert dup.status_code == 409

        # delete + undo
        d = client.delete(f"/api/strategies/{sid}")
        assert d.status_code == 200
        token = d.json()["undo_token"]
        u = client.post(f"/api/strategies/undo-delete/{token}")
        assert u.status_code == 200 and sid in u.json()["restored"]

        # cleanup deployment
        assert client.delete(f"/api/strategies/{sid}").status_code == 200
    finally:
        client.delete(f"/api/strategies/{tid}")
