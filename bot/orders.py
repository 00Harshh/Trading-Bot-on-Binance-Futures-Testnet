"""Order placement and result mapping for Binance USDT-M Futures.

This module is the single point of contact for creating new orders.
All business logic stays here; the CLI simply delegates.
Contains ZERO HTTP logic — only parameter building and response parsing.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from bot.client import BinanceClient
from bot.exceptions import BinanceAPIError

logger = logging.getLogger(__name__)

ORDER_ENDPOINT = "/fapi/v1/order"


@dataclass(frozen=True)
class OrderResult:
    """Immutable representation of an executed order.

    Attributes:
        order_id: Binance-assigned order ID.
        symbol: Trading pair (e.g. ``BTCUSDT``).
        side: ``BUY`` or ``SELL``.
        type: ``MARKET`` or ``LIMIT``.
        status: Order status string (e.g. ``FILLED``, ``NEW``).
        orig_qty: Originally requested quantity.
        executed_qty: Quantity actually filled.
        avg_price: Volume-weighted average fill price.
        time_in_force: Time-in-force policy (e.g. ``GTC``, ``IOC``).
    """

    order_id: int
    symbol: str
    side: str
    type: str
    status: str
    orig_qty: str
    executed_qty: str
    avg_price: str
    time_in_force: str


def _build_params(
    symbol: str,
    side: str,
    order_type: str,
    quantity: str,
    price: str | None,
) -> dict[str, Any]:
    """Construct the parameter dict for POST /fapi/v1/order.

    Enforces string types on quantity and price at the boundary to
    prevent float precision errors even if callers pass wrong types.

    Args:
        symbol: Trading pair.
        side: BUY or SELL.
        order_type: MARKET or LIMIT.
        quantity: Quantity as a string.
        price: Price as a string (LIMIT only) or ``None``.

    Returns:
        Dict of API parameters ready for signing.

    Raises:
        ValueError: If a LIMIT order is missing a price.
    """
    params: dict[str, Any] = {
        "symbol": str(symbol),
        "side": str(side),
        "type": str(order_type),
        "quantity": str(quantity),
    }

    if order_type == "LIMIT":
        if price is None:
            raise ValueError(
                "LIMIT orders require a price. This is a programming error — "
                "the validator should have caught this."
            )
        params["timeInForce"] = "GTC"
        params["price"] = str(price)

    return params


def _map_response(data: dict[str, Any]) -> OrderResult:
    """Map raw Binance JSON to an ``OrderResult`` dataclass.

    Uses ``.get()`` with safe defaults for every optional field to prevent
    ``KeyError`` crashes on unexpected response shapes.

    Args:
        data: Parsed JSON response from POST /fapi/v1/order.

    Returns:
        A populated ``OrderResult``.

    Raises:
        BinanceAPIError: If the required ``orderId`` field is missing.
    """
    order_id = data.get("orderId")
    if order_id is None:
        logger.error("Response missing 'orderId': %s", data)
        raise BinanceAPIError(
            code=-1, msg=f"Unexpected response shape — missing 'orderId': {data}",
        )

    return OrderResult(
        order_id=order_id,
        symbol=data.get("symbol", "UNKNOWN"),
        side=data.get("side", "UNKNOWN"),
        type=data.get("type", "UNKNOWN"),
        status=data.get("status", "UNKNOWN"),
        orig_qty=data.get("origQty", "0"),
        executed_qty=data.get("executedQty", "0"),
        avg_price=data.get("avgPrice", "0"),
        time_in_force=data.get("timeInForce", ""),
    )


def place_order(
    client: BinanceClient,
    symbol: str,
    side: str,
    order_type: str,
    quantity: str,
    price: str | None = None,
) -> OrderResult:
    """Place an order on Binance Futures and return a structured result.

    Args:
        client: An authenticated ``BinanceClient`` instance.
        symbol: Trading pair (e.g. ``BTCUSDT``).
        side: ``BUY`` or ``SELL``.
        order_type: ``MARKET`` or ``LIMIT``.
        quantity: Quantity as a string.
        price: Price as a string for LIMIT orders, or ``None`` for MARKET.

    Returns:
        An ``OrderResult`` with the API response fields.

    Raises:
        BinanceAPIError: If the API responds with an error.
    """
    logger.info(
        "Placing %s %s order for %s %s (price=%s)",
        order_type, side, quantity, symbol, price or "MARKET",
    )

    params = _build_params(symbol, side, order_type, quantity, price)
    data = client.post(ORDER_ENDPOINT, params)

    result = _map_response(data)
    logger.info(
        "Order placed — id=%s status=%s executed_qty=%s avg_price=%s",
        result.order_id,
        result.status,
        result.executed_qty,
        result.avg_price,
    )
    return result
