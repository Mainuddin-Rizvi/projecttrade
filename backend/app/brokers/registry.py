"""Broker adapter registry.

Registry-driven so adding a broker = adding an adapter class + one register call.
No core/execution change required. Supported broker names are derived from here,
never hardcoded in the API or UI logic.
"""
from __future__ import annotations

from app.brokers.base import BrokerAdapter
from app.brokers.fyers import FyersBroker
from app.brokers.paper import PaperBroker
from app.brokers.shoonya import ShoonyaBroker


class BrokerRegistry:
    def __init__(self) -> None:
        self._adapters: dict[str, BrokerAdapter] = {}
        self.register(PaperBroker())
        self.register(FyersBroker())
        self.register(ShoonyaBroker())
        # INDstocks is data-only (H-Level / OI) and credential-gated; listed for
        # discovery but has no order adapter yet.
        self._data_only = ["indstocks"]

    def register(self, adapter: BrokerAdapter) -> None:
        self._adapters[adapter.name] = adapter

    def get(self, name: str) -> BrokerAdapter:
        return self._adapters[name]

    def supported(self) -> list[str]:
        return sorted(set(self._adapters.keys()) | set(self._data_only))


broker_registry = BrokerRegistry()
