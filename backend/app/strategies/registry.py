from app.strategies.base import Strategy
from app.strategies.williams_fractal import WilliamsFractalBreakoutStrategy


class StrategyRegistry:
    def __init__(self) -> None:
        self._strategies: dict[str, Strategy] = {}
        self.register(WilliamsFractalBreakoutStrategy())

    def register(self, strategy: Strategy) -> None:
        self._strategies[strategy.strategy_type] = strategy

    def get(self, strategy_type: str) -> Strategy:
        return self._strategies[strategy_type]

    def list_types(self) -> list[str]:
        return sorted(self._strategies.keys())


strategy_registry = StrategyRegistry()
