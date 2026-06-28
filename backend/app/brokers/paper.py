from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy.orm import Session

from app.brokers.base import BrokerAdapter
from app.domain.schemas import Order, OrderRequest


class PaperBroker(BrokerAdapter):
    name = "paper"

    async def connect(self) -> None:
        return None

    async def subscribe(self, symbols: list[str]) -> None:
        return None

    async def place_order(self, request: OrderRequest, db: Session | None = None) -> Order:
        fill_price = request.price if request.price is not None else 0.0
        return Order(
            id=str(uuid4()),
            request=request,
            status="FILLED",
            filled_price=fill_price,
            filled_qty=request.qty,
            message="Paper order filled",
            created_at=datetime.now(timezone.utc),
        )
