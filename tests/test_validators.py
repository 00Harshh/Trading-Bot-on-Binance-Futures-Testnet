"""Tests for bot.validators — pure functions, no mocking required."""

from __future__ import annotations

import pytest

from bot.exceptions import ValidationError
from bot.validators import (
    validate_order_type,
    validate_price,
    validate_quantity,
    validate_side,
    validate_symbol,
)


# ── validate_symbol ──────────────────────────────────────────────────

class TestValidateSymbol:
    def test_uppercase(self):
        assert validate_symbol("btcusdt") == "BTCUSDT"

    def test_strips_whitespace(self):
        assert validate_symbol("  ethusdt  ") == "ETHUSDT"

    def test_already_uppercase(self):
        assert validate_symbol("BTCUSDT") == "BTCUSDT"

    def test_alphanumeric_with_digits(self):
        assert validate_symbol("1INCHUSDT") == "1INCHUSDT"

    def test_empty_string_raises(self):
        with pytest.raises(ValidationError, match="must not be empty"):
            validate_symbol("")

    def test_whitespace_only_raises(self):
        with pytest.raises(ValidationError, match="must not be empty"):
            validate_symbol("   ")

    def test_special_characters_raises(self):
        with pytest.raises(ValidationError, match="alphanumeric"):
            validate_symbol("BTC/USDT")

    def test_non_string_raises(self):
        with pytest.raises(ValidationError, match="must be a string"):
            validate_symbol(123)  # type: ignore[arg-type]


# ── validate_side ────────────────────────────────────────────────────

class TestValidateSide:
    def test_buy(self):
        assert validate_side("buy") == "BUY"

    def test_sell(self):
        assert validate_side("SELL") == "SELL"

    def test_invalid_side_raises(self):
        with pytest.raises(ValidationError, match="BUY or SELL"):
            validate_side("HOLD")

    def test_empty_raises(self):
        with pytest.raises(ValidationError, match="BUY or SELL"):
            validate_side("")


# ── validate_order_type ──────────────────────────────────────────────

class TestValidateOrderType:
    def test_market(self):
        assert validate_order_type("market") == "MARKET"

    def test_limit(self):
        assert validate_order_type("LIMIT") == "LIMIT"

    def test_invalid_type_raises(self):
        with pytest.raises(ValidationError, match="MARKET or LIMIT"):
            validate_order_type("STOP")


# ── validate_quantity ────────────────────────────────────────────────

class TestValidateQuantity:
    def test_valid_integer(self):
        assert validate_quantity("1") == "1"

    def test_valid_decimal(self):
        assert validate_quantity("0.001") == "0.001"

    def test_strips_whitespace(self):
        assert validate_quantity("  0.5  ") == "0.5"

    def test_trailing_zeros_normalised(self):
        result = validate_quantity("1.100")
        assert result == "1.1"

    def test_trailing_dot_normalised(self):
        """'1.' should normalise to '1', not be sent as '1.' to Binance."""
        result = validate_quantity("1.")
        assert result == "1"

    def test_zero_raises(self):
        with pytest.raises(ValidationError, match="must be positive"):
            validate_quantity("0")

    def test_negative_raises(self):
        with pytest.raises(ValidationError, match="must be positive"):
            validate_quantity("-1")

    def test_non_numeric_raises(self):
        with pytest.raises(ValidationError, match="valid number"):
            validate_quantity("abc")

    def test_empty_raises(self):
        with pytest.raises(ValidationError, match="must not be empty"):
            validate_quantity("")

    def test_too_many_decimals_raises(self):
        with pytest.raises(ValidationError, match="at most 8 decimal"):
            validate_quantity("0.123456789")

    def test_eight_decimals_passes(self):
        result = validate_quantity("0.12345678")
        assert result == "0.12345678"

    def test_nan_raises(self):
        with pytest.raises(ValidationError):
            validate_quantity("NaN")

    def test_infinity_raises(self):
        with pytest.raises(ValidationError):
            validate_quantity("Infinity")


# ── validate_price ───────────────────────────────────────────────────

class TestValidatePrice:
    def test_market_ignores_price(self):
        assert validate_price("100.0", "MARKET") is None

    def test_market_none_returns_none(self):
        assert validate_price(None, "MARKET") is None

    def test_limit_valid_price(self):
        assert validate_price("43000.50", "LIMIT") == "43000.5"

    def test_limit_missing_price_raises(self):
        with pytest.raises(ValidationError, match="required for LIMIT"):
            validate_price(None, "LIMIT")

    def test_limit_empty_price_raises(self):
        with pytest.raises(ValidationError, match="required for LIMIT"):
            validate_price("", "LIMIT")

    def test_limit_zero_price_raises(self):
        with pytest.raises(ValidationError, match="must be positive"):
            validate_price("0", "LIMIT")

    def test_limit_negative_price_raises(self):
        with pytest.raises(ValidationError, match="must be positive"):
            validate_price("-50", "LIMIT")

    def test_limit_non_numeric_raises(self):
        with pytest.raises(ValidationError, match="valid number"):
            validate_price("abc", "LIMIT")
