"""Market/execution API tests (need a reachable PostgreSQL). Skips otherwise."""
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


def test_status_endpoints(client):
    assert client.get("/api/fyers/status").status_code == 200
    assert client.get("/api/paper/status").status_code == 200
    assert client.get("/api/paper/live-feed").status_code == 200
    assert client.get("/api/symbols/status").status_code == 200


def test_15m_simulator_creates_and_persists_trades(client):
    from app.core.db import SessionLocal
    from app.db import models as m

    tid = f"mkt-{uuid.uuid4().hex[:8]}"
    client.post("/api/strategies", json={
        "id": tid, "user_id": "operator", "name": "Mkt15m",
        "strategy_type": "previous_15m_high_break", "broker_account_id": "paper-fyers",
        "symbol": "", "timeframe": "15m", "mode": "PAPER", "status": "STOPPED", "capital": 50000,
        "config": {"initial_sl_mode": "PERCENT", "initial_sl_value": 1, "target_mode": "PERCENT",
                   "target_value": 15, "trailing_sl_mode": "POINTS", "trailing_sl_every": 1,
                   "trailing_sl_by": 1, "profit_trail_mode": "PERCENT", "profit_trail_every": 5,
                   "profit_lock_mode": "POINTS", "profit_lock_by": 1},
        "is_template": True, "template_id": tid,
    })
    sid = client.post(f"/api/strategies/{tid}/clone", json={"symbol": "NSE:SIMTEST"}).json()["id"]
    try:
        client.post(f"/api/strategies/{sid}/start")
        r = client.post(f"/api/strategies/{sid}/sample-15m-test")
        assert r.status_code == 200
        assert len(r.json()["new_trades"]) >= 1
        # persisted?
        with SessionLocal() as db:
            n = db.query(m.TradeModel).filter(m.TradeModel.strategy_id == sid).count()
        assert n >= 1
        assert client.get(f"/api/strategies/{sid}/simulator-status").status_code == 200
    finally:
        client.post(f"/api/strategies/{sid}/stop")
        with SessionLocal() as db:
            for t in db.query(m.TradeModel).filter(m.TradeModel.strategy_id == sid).all():
                db.delete(t)
            db.commit()
        client.delete(f"/api/strategies/{sid}")
        client.delete(f"/api/strategies/{tid}")
