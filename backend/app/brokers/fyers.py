from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.brokers import fyers_orders, fyers_sessions
from app.brokers.base import BrokerAdapter
from app.brokers.fyers_auth import FyersAuthError
from app.brokers.fyers_orders import FyersOrderError
from app.domain.schemas import Order, OrderRequest


class FyersBroker(BrokerAdapter):
    """Live FYERS order placement/positions — per broker account.

    Every call resolves `request.broker_account_id` (or an explicit `account_id`)
    to that account's own encrypted credentials via `fyers_sessions` — there is no
    shared/default identity. Market-data ticks are handled separately by
    `app.marketdata.fyers_live.FyersLiveFeed`, not through this adapter.
    """

    name = "fyers"

    async def connect(self) -> None:
        return None

    async def subscribe(self, symbols: list[str]) -> None:
        return None

    async def place_order(self, request: OrderRequest, db: Session | None = None) -> Order:
        if db is None:
            raise RuntimeError("Fyers live order placement requires a database session")
        if not request.broker_account_id:
            raise RuntimeError("Fyers live order placement requires broker_account_id")
        try:
            authorization = fyers_sessions.authorization(db, request.broker_account_id)
            response = fyers_orders.place_order(
                authorization, request.symbol, request.qty, request.side,
                order_type=request.order_type, price=request.price,
            )
        except (FyersAuthError, FyersOrderError) as exc:
            raise RuntimeError(str(exc)) from exc
        return Order(
            id=str(response.get("id", "")),
            request=request,
            status="PLACED",
            filled_price=None,
            filled_qty=0,
            message=response.get("message", "Order placed on Fyers"),
            created_at=datetime.now(timezone.utc),
        )

    async def cancel_order(self, order_id: str, account_id: str, db: Session) -> dict:
        try:
            authorization = fyers_sessions.authorization(db, account_id)
            return fyers_orders.cancel_order(authorization, order_id)
        except (FyersAuthError, FyersOrderError) as exc:
            raise RuntimeError(str(exc)) from exc

    async def get_positions(self, account_id: str, db: Session) -> list[dict]:
        try:
            authorization = fyers_sessions.authorization(db, account_id)
            return fyers_orders.get_positions(authorization)
        except (FyersAuthError, FyersOrderError) as exc:
            raise RuntimeError(str(exc)) from exc

    async def get_orders(self, account_id: str, db: Session) -> list[dict]:
        try:
            authorization = fyers_sessions.authorization(db, account_id)
            return fyers_orders.get_orders(authorization)
        except (FyersAuthError, FyersOrderError) as exc:
            raise RuntimeError(str(exc)) from exc
