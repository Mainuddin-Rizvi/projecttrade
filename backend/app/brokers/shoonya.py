from app.brokers.base import BrokerAdapter
from app.domain.schemas import Order, OrderRequest


class ShoonyaBroker(BrokerAdapter):
    """Live Shoonya order placement. Credential-gated, enabled after the
    FYERS paper/live path is stable."""

    name = "shoonya"

    async def connect(self) -> None:
        raise NotImplementedError("Shoonya live integration is credential-gated.")

    async def subscribe(self, symbols: list[str]) -> None:
        raise NotImplementedError("Shoonya market data subscription is not wired yet.")

    async def place_order(self, request: OrderRequest) -> Order:
        raise NotImplementedError("Shoonya live order placement is credential-gated.")
