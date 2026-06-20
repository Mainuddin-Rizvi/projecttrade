from abc import ABC, abstractmethod

from app.domain.schemas import Order, OrderRequest, Tick


class BrokerAdapter(ABC):
    """Common interface every broker adapter implements.

    Adding a new broker means adding an adapter and registering it in
    `broker_registry` — no changes to the execution or strategy engines.
    """

    name: str

    @abstractmethod
    async def connect(self) -> None:
        raise NotImplementedError

    @abstractmethod
    async def subscribe(self, symbols: list[str]) -> None:
        raise NotImplementedError

    @abstractmethod
    async def place_order(self, request: OrderRequest) -> Order:
        raise NotImplementedError

    async def stream_ticks(self):
        if False:
            yield Tick
