from datetime import datetime, timezone

from app.domain.enums import OrderSide
from app.domain.schemas import Candle, Signal, StrategyInstance
from app.strategies.base import Strategy


class WilliamsFractalBreakoutStrategy(Strategy):
    strategy_type = "williams_fractal_breakout"

    def __init__(self) -> None:
        self.highs: dict[str, list[float]] = {}
        self.lows: dict[str, list[float]] = {}
        self.active_swing_high: dict[str, float] = {}
        self.buy_armed: dict[str, bool] = {}

    def on_candle(self, instance: StrategyInstance, candle: Candle) -> list[Signal]:
        key = instance.id
        fractal_bars = int(instance.config.get("fractal_bars", 2))
        self.highs.setdefault(key, []).append(candle.high)
        self.lows.setdefault(key, []).append(candle.low)
        highs = self.highs[key]

        max_window = fractal_bars * 2 + 1
        if len(highs) >= max_window:
            window = highs[-max_window:]
            center = window[fractal_bars]
            if center == max(window):
                self.active_swing_high[key] = center
                self.buy_armed[key] = True

        swing_high = self.active_swing_high.get(key)
        if not swing_high or not self.buy_armed.get(key, False):
            return []

        if candle.high >= swing_high:
            qty = int(instance.capital // swing_high)
            if qty <= 0:
                return []
            self.buy_armed[key] = False
            return [
                Signal(
                    strategy_id=instance.id,
                    symbol=instance.symbol,
                    side=OrderSide.BUY,
                    price=swing_high,
                    qty=qty,
                    reason="Williams fractal swing high breakout",
                    timestamp=datetime.now(timezone.utc),
                )
            ]
        return []
