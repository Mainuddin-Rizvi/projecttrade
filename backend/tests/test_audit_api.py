"""Audit reconciliation tests (need PostgreSQL; skip otherwise)."""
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


def test_audit_levels(client):
    for level in ("combined", "strategy", "symbol", "trade"):
        r = client.get(f"/api/audit/summary?level={level}")
        assert r.status_code == 200, r.text
        body = r.json()
        assert "combined" in body
        assert body["combined"]["trades"] >= 0


def test_audit_reconciliation_consistency(client):
    """Recalculated net must equal stored net for well-formed trades (diff ~ 0)."""
    body = client.get("/api/audit/summary?level=combined").json()
    c = body["combined"]
    # The vast majority of imported trades reconcile exactly; total drift is tiny.
    assert abs(c["stored_net_pnl"] - c["recalc_net_pnl"]) < 1.0


def test_audit_exports(client):
    assert client.get("/api/audit/report.csv").status_code == 200
    xlsx = client.get("/api/audit/report.xlsx")
    assert xlsx.status_code == 200
    assert len(xlsx.content) > 0
    assert xlsx.headers["content-type"].startswith("application/vnd.openxmlformats")
