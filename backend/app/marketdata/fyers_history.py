"""FYERS historical candle fetch — ported verbatim (import paths only changed)."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from app.brokers.fyers_auth import FyersAuthError, global_authorization
from app.domain.schemas import Candle

HISTORY_URL = "https://api-t1.fyers.in/data/history"
RESOLUTIONS = {
    "5s": "5S",
    "1m": "1",
    "3m": "3",
    "5m": "5",
    "15m": "15",
    "30m": "30",
    "60m": "60",
    "D": "D",
    "W": "W",
    "M": "M",
}
RESOLUTION_MINUTES = {
    "5s": 1 / 12,
    "1m": 1,
    "3m": 3,
    "5m": 5,
    "15m": 15,
    "30m": 30,
    "60m": 60,
    "D": 1440,
    "W": 10080,
    "M": 43200,
}


class FyersHistoryError(Exception):
    pass


def fetch_history(
    symbol: str,
    timeframe: str,
    date_from: str,
    date_to: str,
    authorization: str | None = None,
) -> list[Candle]:
    """Fetch FYERS candles. `authorization` ("client_id:token") selects the account;
    defaults to the global FYERS credentials when not provided."""
    resolution = RESOLUTIONS.get(timeframe)
    if not resolution:
        raise FyersHistoryError(f"Unsupported timeframe: {timeframe}")
    try:
        authorization = authorization or global_authorization()
    except FyersAuthError as exc:
        raise FyersHistoryError(str(exc)) from exc

    query = urlencode(
        {
            "symbol": symbol,
            "resolution": resolution,
            "date_format": "1",
            "range_from": date_from,
            "range_to": date_to,
            "cont_flag": "1",
        }
    )
    request = Request(
        f"{HISTORY_URL}?{query}",
        headers={
            "Authorization": authorization,
            "Accept": "application/json",
            "User-Agent": "SMA-Trading-Co/1.0",
        },
    )
    try:
        with urlopen(request, timeout=30) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        body = exc.read().decode("utf-8", errors="ignore")
        if exc.code in {401, 403}:
            raise FyersHistoryError(
                "Fyers session expired or is unauthorized. Click 'Reconnect Fyers', "
                "complete login, then run the backtest again."
            ) from exc
        raise FyersHistoryError(f"Fyers history failed: HTTP {exc.code}. {body}") from exc
    except Exception as exc:
        raise FyersHistoryError(f"Fyers history failed: {exc}") from exc

    if payload.get("s") != "ok":
        raise FyersHistoryError(payload.get("message") or f"Fyers history returned: {payload}")

    raw_candles = payload.get("candles") or []
    candles_by_timestamp: dict[int, Candle] = {}
    for row in raw_candles:
        if len(row) < 6:
            continue
        timestamp = int(row[0])
        start = datetime.fromtimestamp(timestamp, tz=timezone.utc)
        end = start + timedelta(minutes=RESOLUTION_MINUTES[timeframe])
        candles_by_timestamp[timestamp] = Candle(
            symbol=symbol,
            timeframe=timeframe,
            open=float(row[1]),
            high=float(row[2]),
            low=float(row[3]),
            close=float(row[4]),
            volume=float(row[5]),
            start=start,
            end=end,
        )
    return [candles_by_timestamp[key] for key in sorted(candles_by_timestamp)]
