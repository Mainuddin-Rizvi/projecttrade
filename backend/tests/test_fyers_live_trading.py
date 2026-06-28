"""Live FYERS order placement / positions / tick-feed routing.

No real FYERS access happens here: `fyers_orders` HTTP calls are mocked at the
`urlopen` boundary, and the SDK-dependent WS path is exercised only through its
pure-Python pieces (`_route_tick`, account/credential resolution). Needs Postgres
for the broker-account fixtures; skips otherwise.
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

import pytest
from sqlalchemy import text

from app.brokers import fyers_orders
from app.brokers.fyers import FyersBroker
from app.brokers.fyers_orders import FyersOrderError
from app.core.db import SessionLocal, engine
from app.core.security import encrypt_dict
from app.db import models as m
from app.domain.enums import OrderSide, OrderType
from app.domain.schemas import OrderRequest
from app.marketdata.fyers_live import FyersLiveFeed


def _db_available() -> bool:
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


pytestmark = pytest.mark.skipif(not _db_available(), reason="PostgreSQL not reachable")


class _FakeResponse:
    def __init__(self, payload: dict) -> None:
        self._payload = payload

    def read(self) -> bytes:
        return json.dumps(self._payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


@pytest.fixture()
def fyers_account():
    user_id = f"user-{uuid.uuid4().hex[:8]}"
    account_id = f"fyers-{uuid.uuid4().hex[:8]}"
    with SessionLocal() as db:
        db.add(m.UserModel(id=user_id, name="Test"))
        db.add(
            m.BrokerAccountModel(
                id=account_id,
                user_id=user_id,
                broker="fyers",
                display_name="Test - fyers",
                connected=True,
                credentials_configured=True,
                encrypted_credentials=encrypt_dict(
                    {"client_id": "FAKE-100", "api_secret": "shh", "redirect_uri": "http://x/cb"}
                ),
            )
        )
        db.commit()
    yield account_id
    with SessionLocal() as db:
        acc = db.get(m.BrokerAccountModel, account_id)
        if acc:
            db.delete(acc)
        user = db.get(m.UserModel, user_id)
        if user:
            db.delete(user)
        db.commit()


# ---- fyers_orders: raw REST helpers (urlopen mocked) ----

def test_place_order_builds_correct_payload_and_parses_response():
    captured = {}

    def fake_urlopen(request, timeout=20):
        captured["url"] = request.full_url
        captured["method"] = request.get_method()
        captured["body"] = json.loads(request.data.decode("utf-8"))
        captured["auth"] = request.get_header("Authorization")
        return _FakeResponse({"s": "ok", "id": "ORD123", "message": "Order submitted"})

    with patch("app.brokers.fyers_orders.urlopen", fake_urlopen):
        response = fyers_orders.place_order("FAKE-100:tok", "NSE:SBIN-EQ", 10, OrderSide.BUY, OrderType.MARKET)

    assert response["id"] == "ORD123"
    assert captured["method"] == "POST"
    assert captured["auth"] == "FAKE-100:tok"
    assert captured["body"]["symbol"] == "NSE:SBIN-EQ"
    assert captured["body"]["qty"] == 10
    assert captured["body"]["side"] == 1  # BUY
    assert captured["body"]["type"] == 2  # MARKET


def test_place_order_raises_on_rejection():
    def fake_urlopen(request, timeout=20):
        return _FakeResponse({"s": "error", "message": "Insufficient funds"})

    with patch("app.brokers.fyers_orders.urlopen", fake_urlopen):
        with pytest.raises(FyersOrderError, match="Insufficient funds"):
            fyers_orders.place_order("FAKE-100:tok", "NSE:SBIN-EQ", 10, OrderSide.BUY)


def test_get_positions_returns_net_positions_list():
    def fake_urlopen(request, timeout=20):
        return _FakeResponse({"s": "ok", "netPositions": [{"symbol": "NSE:SBIN-EQ", "netQty": 10}]})

    with patch("app.brokers.fyers_orders.urlopen", fake_urlopen):
        positions = fyers_orders.get_positions("FAKE-100:tok")

    assert positions == [{"symbol": "NSE:SBIN-EQ", "netQty": 10}]


def test_cancel_order_sends_delete_with_id():
    captured = {}

    def fake_urlopen(request, timeout=20):
        captured["method"] = request.get_method()
        captured["body"] = json.loads(request.data.decode("utf-8"))
        return _FakeResponse({"s": "ok", "id": "ORD123"})

    with patch("app.brokers.fyers_orders.urlopen", fake_urlopen):
        fyers_orders.cancel_order("FAKE-100:tok", "ORD123")

    assert captured["method"] == "DELETE"
    assert captured["body"] == {"id": "ORD123"}


# ---- FyersBroker: per-account routing ----

@pytest.mark.anyio
async def test_fyers_broker_place_order_uses_the_requesting_accounts_credentials(fyers_account):
    request = OrderRequest(
        user_id="u1", broker_account_id=fyers_account, strategy_id="s1",
        symbol="NSE:SBIN-EQ", side=OrderSide.BUY, qty=5,
    )

    def fake_urlopen(req, timeout=20):
        assert req.get_header("Authorization") == "FAKE-100:realtoken"
        return _FakeResponse({"s": "ok", "id": "ORD9", "message": "ok"})

    with patch("app.brokers.fyers_sessions.fyers_auth.load_access_token", return_value="FAKE-100:realtoken"):
        with patch("app.brokers.fyers_orders.urlopen", fake_urlopen):
            with SessionLocal() as db:
                order = await FyersBroker().place_order(request, db)

    assert order.id == "ORD9"
    assert order.status == "PLACED"


@pytest.mark.anyio
async def test_fyers_broker_place_order_without_db_raises_clearly():
    request = OrderRequest(
        user_id="u1", broker_account_id="acct-x", strategy_id="s1",
        symbol="NSE:SBIN-EQ", side=OrderSide.BUY, qty=5,
    )
    with pytest.raises(RuntimeError, match="database session"):
        await FyersBroker().place_order(request, db=None)


@pytest.mark.anyio
async def test_fyers_broker_place_order_with_incomplete_credentials_raises_clearly():
    user_id = f"user-{uuid.uuid4().hex[:8]}"
    account_id = f"fyers-{uuid.uuid4().hex[:8]}"
    with SessionLocal() as db:
        db.add(m.UserModel(id=user_id, name="NoCreds"))
        db.add(m.BrokerAccountModel(id=account_id, user_id=user_id, broker="fyers", display_name="NoCreds - fyers"))
        db.commit()
    try:
        request = OrderRequest(
            user_id=user_id, broker_account_id=account_id, strategy_id="s1",
            symbol="NSE:SBIN-EQ", side=OrderSide.BUY, qty=5,
        )
        with SessionLocal() as db:
            with pytest.raises(RuntimeError, match="client_id not configured"):
                await FyersBroker().place_order(request, db)
    finally:
        with SessionLocal() as db:
            acc = db.get(m.BrokerAccountModel, account_id)
            if acc:
                db.delete(acc)
            user = db.get(m.UserModel, user_id)
            if user:
                db.delete(user)
            db.commit()


# ---- ExecutionEngine: PAPER still works, LIVE routes to the right account/adapter ----

@pytest.mark.anyio
async def test_execution_engine_still_places_paper_orders(fyers_account):
    from app.execution.engine import execution_engine
    from app.domain.schemas import RiskLimits

    request = OrderRequest(
        user_id="u1", broker_account_id=fyers_account, strategy_id="s1",
        symbol="NSE:SBIN-EQ", side=OrderSide.BUY, qty=1, mode="PAPER",
    )
    with SessionLocal() as db:
        order = await execution_engine.place_order(request, RiskLimits(), kill_switch=False, db=db)
    assert order.status == "FILLED"


@pytest.mark.anyio
async def test_execution_engine_live_order_routes_to_fyers_adapter(fyers_account):
    from app.execution.engine import execution_engine
    from app.domain.schemas import RiskLimits

    request = OrderRequest(
        user_id="u1", broker_account_id=fyers_account, strategy_id="s1",
        symbol="NSE:SBIN-EQ", side=OrderSide.BUY, qty=1, mode="LIVE",
    )
    limits = RiskLimits(master_live_enabled=True)

    def fake_urlopen(req, timeout=20):
        return _FakeResponse({"s": "ok", "id": "ORDLIVE1", "message": "ok"})

    with patch("app.brokers.fyers_sessions.fyers_auth.load_access_token", return_value="FAKE-100:realtoken"):
        with patch("app.brokers.fyers_orders.urlopen", fake_urlopen):
            with SessionLocal() as db:
                order = await execution_engine.place_order(request, limits, kill_switch=False, db=db)
    assert order.id == "ORDLIVE1"


@pytest.mark.anyio
async def test_execution_engine_live_order_unknown_account_raises():
    from app.execution.engine import execution_engine
    from app.domain.schemas import RiskLimits

    request = OrderRequest(
        user_id="u1", broker_account_id="does-not-exist", strategy_id="s1",
        symbol="NSE:SBIN-EQ", side=OrderSide.BUY, qty=1, mode="LIVE",
    )
    with SessionLocal() as db:
        with pytest.raises(RuntimeError, match="not found"):
            await execution_engine.place_order(request, RiskLimits(master_live_enabled=True), False, db)


# ---- Live tick feed: pure routing logic (no SDK / network involved) ----

def test_route_tick_forwards_parsed_fields_to_paper_engine():
    feed = FyersLiveFeed()
    received = {}

    def fake_on_quote(symbol, ltp, bid, ask, timestamp, volume=0):
        received.update(symbol=symbol, ltp=ltp, bid=bid, ask=ask, volume=volume)

    with patch("app.execution.paper_live.live_paper_engine.on_quote", fake_on_quote):
        feed._route_tick({
            "symbol": "NSE:SBIN-EQ", "ltp": 825.5, "bid_price": 825.4, "ask_price": 825.6,
            "vol_traded_today": 12345,
        })

    assert received == {"symbol": "NSE:SBIN-EQ", "ltp": 825.5, "bid": 825.4, "ask": 825.6, "volume": 12345}


def test_route_tick_ignores_malformed_messages():
    feed = FyersLiveFeed()
    with patch("app.execution.paper_live.live_paper_engine.on_quote") as mock_on_quote:
        feed._route_tick({"symbol": "NSE:SBIN-EQ"})  # no ltp
        feed._route_tick({})  # nothing at all
    mock_on_quote.assert_not_called()
    assert feed.last_error == ""


def test_feed_degrades_gracefully_without_sdk_or_connected_account():
    feed = FyersLiveFeed()
    with patch.object(feed, "_sdk_available", return_value=False):
        feed.start()
    assert feed.connected is False
    assert "fyers-apiv3" in feed.error or "connected Fyers" in feed.error


def test_feed_finds_a_connected_accounts_authorization(fyers_account):
    feed = FyersLiveFeed()
    with patch("app.brokers.fyers_sessions.fyers_auth.load_access_token", return_value="FAKE-100:realtoken"):
        assert feed._find_connected_authorization() == "FAKE-100:realtoken"
