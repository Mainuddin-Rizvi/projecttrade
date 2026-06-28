"""FYERS order/position REST calls — raw HTTP, same style as fyers_auth/fyers_history.

No FYERS SDK dependency: these are plain authenticated HTTP calls keyed by the
caller-supplied `authorization` ("client_id:access_token"), exactly like
`fyers_history.fetch_history`. The caller (FyersBroker) resolves which account's
authorization to use.
"""
from __future__ import annotations

import json
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from app.domain.enums import OrderSide, OrderType

ORDERS_URL = "https://api-t1.fyers.in/api/v3/orders/sync"
POSITIONS_URL = "https://api-t1.fyers.in/api/v3/positions"
ORDERS_LIST_URL = "https://api-t1.fyers.in/api/v3/orders"

# https://myapi.fyers.in/docs : order `type` / `side` are integer codes.
_ORDER_TYPE_CODE = {OrderType.LIMIT: 1, OrderType.MARKET: 2, OrderType.STOP: 3}
_SIDE_CODE = {OrderSide.BUY: 1, OrderSide.SELL: -1}


class FyersOrderError(Exception):
    pass


def _call(url: str, authorization: str, method: str = "GET", payload: dict | None = None) -> dict:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    request = Request(
        url,
        data=data,
        method=method,
        headers={
            "Authorization": authorization,
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "SMA-Trading-Co/1.0",
        },
    )
    try:
        with urlopen(request, timeout=20) as response_obj:
            return json.loads(response_obj.read().decode("utf-8"))
    except HTTPError as exc:
        body = exc.read().decode("utf-8", errors="ignore")
        if exc.code in {401, 403}:
            raise FyersOrderError(
                "Fyers session expired or is unauthorized. Reconnect this account's FYERS login."
            ) from exc
        raise FyersOrderError(f"Fyers request failed: HTTP {exc.code}. {body}") from exc
    except Exception as exc:
        raise FyersOrderError(f"Fyers request failed: {exc}") from exc


def place_order(
    authorization: str,
    symbol: str,
    qty: int,
    side: OrderSide,
    order_type: OrderType = OrderType.MARKET,
    price: float | None = None,
    product_type: str = "INTRADAY",
) -> dict:
    payload = {
        "symbol": symbol,
        "qty": qty,
        "type": _ORDER_TYPE_CODE.get(order_type, 2),
        "side": _SIDE_CODE.get(side, 1),
        "productType": product_type,
        "limitPrice": price if order_type == OrderType.LIMIT and price else 0,
        "stopPrice": price if order_type == OrderType.STOP and price else 0,
        "validity": "DAY",
        "disclosedQty": 0,
        "offlineOrder": False,
    }
    response = _call(ORDERS_URL, authorization, method="POST", payload=payload)
    if response.get("s") != "ok":
        raise FyersOrderError(response.get("message") or f"Fyers order rejected: {response}")
    return response


def cancel_order(authorization: str, order_id: str) -> dict:
    response = _call(ORDERS_URL, authorization, method="DELETE", payload={"id": order_id})
    if response.get("s") != "ok":
        raise FyersOrderError(response.get("message") or f"Fyers cancel rejected: {response}")
    return response


def get_positions(authorization: str) -> list[dict]:
    response = _call(POSITIONS_URL, authorization, method="GET")
    if response.get("s") != "ok":
        raise FyersOrderError(response.get("message") or f"Fyers positions fetch failed: {response}")
    return response.get("netPositions", [])


def get_orders(authorization: str) -> list[dict]:
    response = _call(ORDERS_LIST_URL, authorization, method="GET")
    if response.get("s") != "ok":
        raise FyersOrderError(response.get("message") or f"Fyers orders fetch failed: {response}")
    return response.get("orderBook", [])
