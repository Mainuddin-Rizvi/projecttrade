from app.brokers.base import BrokerAdapter
from app.domain.schemas import Order, OrderRequest


class FyersBroker(BrokerAdapter):
    """Live FYERS order placement. Credential-gated: enabled once API
    credentials are configured and the master-live switch is on."""

    name = "fyers"

    async def connect(self) -> None:
        raise NotImplementedError(
            "Fyers live integration is enabled after API credentials are configured."
        )

    async def subscribe(self, symbols: list[str]) -> None:
        raise NotImplementedError("Fyers market data subscription is not wired for live orders yet.")

    async def place_order(self, request: OrderRequest) -> Order:
        raise NotImplementedError("Fyers live order placement is credential-gated.")
