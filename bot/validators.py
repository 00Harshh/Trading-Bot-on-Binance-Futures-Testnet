"""Input validators for CLI arguments.

Every function either returns the cleaned value or raises
``ValidationError`` with a human-readable message.

Uses ``decimal.Decimal`` for numeric validation to avoid IEEE-754
floating-point precision issues that are critical in financial contexts.
"""

from __future__ import annotations

import logging
import re
from decimal import Decimal, InvalidOperation

from bot.enums import OrderSide, OrderType
from bot.exceptions import ValidationError

logger = logging.getLogger(__name__)


def validate_symbol(s: str) -> str:
    """Strip, uppercase, and verify the trading symbol is non-empty alphanumeric.

    Args:
        s: Raw symbol string (e.g. ``"btcusdt"``).

    Returns:
        Uppercased symbol.

    Raises:
        ValidationError: If the symbol is empty or contains non-alphanumeric chars.
    """
    if not isinstance(s, str):
        raise ValidationError(f"Symbol must be a string. Got: {type(s).__name__}")
    cleaned = s.strip().upper()
    if not cleaned:
        raise ValidationError("Symbol must not be empty.")
    if not re.fullmatch(r"[A-Z0-9]+", cleaned):
        raise ValidationError(
            f"Symbol must be alphanumeric (letters and digits only). Got: '{s}'"
        )
    logger.debug("Validated symbol: %s", cleaned)
    return cleaned


def validate_side(s: str) -> str:
    """Validate order side (BUY or SELL).

    Args:
        s: Raw side string.

    Returns:
        Uppercased side.

    Raises:
        ValidationError: If the side is not BUY or SELL.
    """
    if not isinstance(s, str):
        raise ValidationError(f"Side must be a string. Got: {type(s).__name__}")
    cleaned = s.strip().upper()
    try:
        side = OrderSide(cleaned)
    except ValueError:
        raise ValidationError(
            f"Side must be BUY or SELL (case-insensitive). Got: '{s}'"
        ) from None
    logger.debug("Validated side: %s", side)
    return side


def validate_order_type(t: str) -> str:
    """Validate order type (MARKET or LIMIT).

    Args:
        t: Raw order-type string.

    Returns:
        Uppercased order type.

    Raises:
        ValidationError: If the type is not MARKET or LIMIT.
    """
    if not isinstance(t, str):
        raise ValidationError(f"Order type must be a string. Got: {type(t).__name__}")
    cleaned = t.strip().upper()
    try:
        order_type = OrderType(cleaned)
    except ValueError:
        raise ValidationError(
            f"Order type must be MARKET or LIMIT (case-insensitive). Got: '{t}'"
        ) from None
    logger.debug("Validated order type: %s", order_type)
    return order_type


def validate_quantity(q: str) -> str:
    """Validate that the quantity is a positive number with at most 8 decimals.

    Uses ``decimal.Decimal`` to avoid IEEE-754 floating-point precision
    issues that plague financial systems.

    Args:
        q: Raw quantity string (e.g. ``"0.001"``).

    Returns:
        Normalised quantity as a string (Binance expects string quantities).

    Raises:
        ValidationError: If the quantity is not a positive number or has
            too many decimal places.
    """
    if not isinstance(q, str):
        raise ValidationError(f"Quantity must be a string. Got: {type(q).__name__}")

    q = q.strip()
    if not q:
        raise ValidationError("Quantity must not be empty.")

    try:
        value = Decimal(q)
    except InvalidOperation:
        raise ValidationError(
            f"Quantity must be a valid number. Got: '{q}'"
        ) from None

    if value.is_nan() or value.is_infinite():
        raise ValidationError(f"Quantity must be a finite number. Got: '{q}'")

    if value <= 0:
        raise ValidationError(f"Quantity must be positive. Got: '{q}'")

    # Check decimal precision (Binance max is 8, most pairs use 3)
    sign, digits, exponent = value.as_tuple()
    if exponent < 0 and abs(exponent) > 8:
        raise ValidationError(
            f"Quantity must have at most 8 decimal places. Got: '{q}'"
        )

    # Normalise: remove trailing dot (e.g. "1." -> "1")
    normalised = str(value.normalize())
    if normalised.endswith("."):
        normalised = normalised[:-1]
    # Handle edge case where Decimal("0E+2").normalize() gives "0E+2"
    if "E" in normalised or "e" in normalised:
        normalised = f"{value:f}".rstrip("0").rstrip(".")

    logger.debug("Validated quantity: %s (raw: %s)", normalised, q)
    return normalised


def validate_price(p: str | None, order_type: str) -> str | None:
    """Validate the price depending on the order type.

    For LIMIT orders the price is required and must be a positive number.
    For MARKET orders the price is ignored (returns ``None``).

    Uses ``decimal.Decimal`` for the same precision reasons as
    ``validate_quantity``.

    Args:
        p: Raw price string, or ``None``.
        order_type: Already-validated order type (``"MARKET"`` or ``"LIMIT"``).

    Returns:
        The price as a string for LIMIT orders, or ``None`` for MARKET orders.

    Raises:
        ValidationError: If a LIMIT order has no price or an invalid price.
    """
    if order_type == "MARKET":
        return None

    # LIMIT order — price is mandatory
    if p is None or (isinstance(p, str) and p.strip() == ""):
        raise ValidationError("Price is required for LIMIT orders.")

    p = p.strip()
    try:
        value = Decimal(p)
    except InvalidOperation:
        raise ValidationError(f"Price must be a valid number. Got: '{p}'") from None

    if value <= 0:
        raise ValidationError(f"Price must be positive. Got: '{p}'")

    if value.is_nan() or value.is_infinite():
        raise ValidationError(f"Price must be a finite number. Got: '{p}'")

    # Normalise
    normalised = str(value.normalize())
    if normalised.endswith("."):
        normalised = normalised[:-1]
    if "E" in normalised or "e" in normalised:
        normalised = f"{value:f}".rstrip("0").rstrip(".")

    logger.debug("Validated price: %s (raw: %s)", normalised, p)
    return normalised
