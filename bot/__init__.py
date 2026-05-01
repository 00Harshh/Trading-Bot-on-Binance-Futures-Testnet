"""Binance Futures Testnet trading bot package."""

from bot.client import BinanceClient
from bot.enums import OrderSide, OrderType
from bot.exceptions import BinanceAPIError, ValidationError
from bot.orders import place_order, OrderResult
from bot.validators import (
    validate_symbol,
    validate_side,
    validate_order_type,
    validate_quantity,
    validate_price,
)
from bot.logging_config import setup_logging

__all__ = [
    "BinanceClient",
    "BinanceAPIError",
    "ValidationError",
    "OrderSide",
    "OrderType",
    "place_order",
    "OrderResult",
    "validate_symbol",
    "validate_side",
    "validate_order_type",
    "validate_quantity",
    "validate_price",
    "setup_logging",
]

