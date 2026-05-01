"""Domain enumerations for Binance Futures orders.

Using ``StrEnum`` (Python 3.11+) so values are directly usable as
strings in API parameters without calling ``.value``.
"""

from __future__ import annotations

from enum import StrEnum


class OrderSide(StrEnum):
    """Valid order sides for Binance Futures."""

    BUY = "BUY"
    SELL = "SELL"


class OrderType(StrEnum):
    """Valid order types supported by this bot."""

    MARKET = "MARKET"
    LIMIT = "LIMIT"
