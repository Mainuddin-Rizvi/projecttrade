from __future__ import annotations

from abc import ABC, abstractmethod

from sqlalchemy.orm import Session

from app.domain.schemas import Order, OrderRequest, Tick


class BrokerAdapter(ABC):
    """Common interface every broker adapter implements.

    Adding a new broker means adding an adapter and registering it in
    `broker_registry` — no changes to the execution or strategy engines. `db` is
    threaded through explicitly (no hidden globals) so an adapter can resolve a
    specific broker account's own credentials/token.
    """

    name: str

    @abstractmethod
    async def connect(self) -> None:
        raise NotImplementedError

    @abstractmethod
    async def subscribe(self, symbols: list[str]) -> None:
        raise NotImplementedError

    @abstractmethod
    async def place_order(self, request: OrderRequest, db: Session | None = None) -> Order:
        raise NotImplementedError

    async def cancel_order(self, order_id: str, account_id: str, db: Session) -> dict:
        raise NotImplementedError(f"{self.name} does not support order cancellation.")

    async def get_positions(self, account_id: str, db: Session) -> list[dict]:
        raise NotImplementedError(f"{self.name} does not support live position fetch.")

    async def get_orders(self, account_id: str, db: Session) -> list[dict]:
        raise NotImplementedError(f"{self.name} does not support live order-book fetch.")

    async def stream_ticks(self):
        if False:
            yield Tick
