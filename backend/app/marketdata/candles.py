from datetime import datetime

from app.domain.schemas import Candle, Tick


class CandleBuilder:
    def __init__(self, timeframe_seconds: int) -> None:
        self.timeframe_seconds = timeframe_seconds
        self.current: dict[str, Candle] = {}

    def update(self, tick: Tick) -> Candle | None:
        bucket = int(tick.timestamp.timestamp()) // self.timeframe_seconds * self.timeframe_seconds
        start = datetime.fromtimestamp(bucket, tz=tick.timestamp.tzinfo)
        end = datetime.fromtimestamp(bucket + self.timeframe_seconds, tz=tick.timestamp.tzinfo)
        current = self.current.get(tick.symbol)

        if current is None or current.start != start:
            closed = current
            self.current[tick.symbol] = Candle(
                symbol=tick.symbol,
                timeframe=f"{self.timeframe_seconds}s",
                open=tick.price,
                high=tick.price,
                low=tick.price,
                close=tick.price,
                volume=tick.volume,
                start=start,
                end=end,
            )
            return closed

        current.high = max(current.high, tick.price)
        current.low = min(current.low, tick.price)
        current.close = tick.price
        current.volume += tick.volume
        return None
