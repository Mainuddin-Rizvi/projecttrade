from abc import ABC, abstractmethod

from app.domain.schemas import Candle, Signal, StrategyInstance


class Strategy(ABC):
    strategy_type: str

    @abstractmethod
    def on_candle(self, instance: StrategyInstance, candle: Candle) -> list[Signal]:
        raise NotImplementedError
