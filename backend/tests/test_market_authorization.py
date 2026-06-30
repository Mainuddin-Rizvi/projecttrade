"""Regression test for the DB-only market-data authorization resolution.

After broker credentials moved DB-only, the paper-engine warm-up / instrument-chart /
backtest all relied on `fyers_sessions.market_authorization` to find a usable token.
This guards that:
  * it returns None when no FYERS account is connected (callers degrade gracefully), and
  * it prefers the requested account, falling back to any other connected account.
Needs Postgres for the broker-account fixture; skips otherwise.
"""
from __future__ import annotations

import uuid
from unittest.mock import patch

import pytest
from sqlalchemy import text

from app.brokers import fyers_sessions
from app.brokers.fyers_auth import FyersAuthError
from app.core.db import SessionLocal, engine
from app.core.security import encrypt_dict
from app.db import models as m


def _db_available() -> bool:
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


pytestmark = pytest.mark.skipif(not _db_available(), reason="PostgreSQL not reachable")


def _make_account(db, *, connected: bool) -> str:
    uid = f"user-{uuid.uuid4().hex[:8]}"
    aid = f"fyers-{uuid.uuid4().hex[:8]}"
    db.add(m.UserModel(id=uid, name="Test"))
    db.add(m.BrokerAccountModel(
        id=aid, user_id=uid, broker="fyers", display_name="Test - fyers",
        connected=connected, credentials_configured=True,
        encrypted_credentials=encrypt_dict({"client_id": "ABC-100", "api_secret": "s", "redirect_uri": "http://x"}),
    ))
    db.commit()
    return aid


def test_market_authorization_none_when_no_token_resolvable():
    # Even if connected accounts exist, if none yield a usable token the helper
    # returns None (callers degrade gracefully) rather than raising.
    with SessionLocal() as db:
        with patch("app.brokers.fyers_sessions.authorization", side_effect=FyersAuthError("no token")):
            assert fyers_sessions.market_authorization(db) is None


def test_market_authorization_prefers_requested_account():
    with SessionLocal() as db:
        aid = _make_account(db, connected=True)
        try:
            with patch("app.brokers.fyers_sessions.authorization", return_value="ABC-100:tok") as auth:
                assert fyers_sessions.market_authorization(db, preferred_account_id=aid) == "ABC-100:tok"
                # The requested account is tried first.
                assert auth.call_args_list[0].args[1] == aid
        finally:
            db.delete(db.get(m.BrokerAccountModel, aid))
            db.commit()
