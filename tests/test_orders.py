"""Tests for bot.orders — param building and response mapping."""

from __future__ import annotations

import pytest

from bot.exceptions import BinanceAPIError
from bot.orders import OrderResult, _build_params, _map_response
from tests.conftest import SAMPLE_ORDER_RESPONSE


class TestBuildParams:
    def test_market_order(self):
        params = _build_params("BTCUSDT", "BUY", "MARKET", "0.001", None)
        assert params == {
            "symbol": "BTCUSDT",
            "side": "BUY",
            "type": "MARKET",
            "quantity": "0.001",
        }
        assert "timeInForce" not in params
        assert "price" not in params

    def test_limit_order(self):
        params = _build_params("ETHUSDT", "SELL", "LIMIT", "0.01", "4000.00")
        assert params["type"] == "LIMIT"
        assert params["timeInForce"] == "GTC"
        assert params["price"] == "4000.00"
        assert params["quantity"] == "0.01"

    def test_limit_without_price_raises(self):
        with pytest.raises(ValueError, match="LIMIT orders require a price"):
            _build_params("BTCUSDT", "BUY", "LIMIT", "1", None)

    def test_values_are_strings(self):
        """Ensure str() wrapping works even if non-string is passed."""
        params = _build_params("BTCUSDT", "BUY", "MARKET", 0.001, None)  # type: ignore
        assert isinstance(params["quantity"], str)


class TestMapResponse:
    def test_full_response(self):
        result = _map_response(SAMPLE_ORDER_RESPONSE)
        assert isinstance(result, OrderResult)
        assert result.order_id == 123456789
        assert result.symbol == "BTCUSDT"
        assert result.side == "BUY"
        assert result.type == "MARKET"
        assert result.status == "FILLED"
        assert result.orig_qty == "0.001"
        assert result.executed_qty == "0.001"
        assert result.avg_price == "43210.50"
        assert result.time_in_force == "GTC"

    def test_missing_optional_fields_use_defaults(self):
        """If Binance omits optional fields, safe defaults are used."""
        minimal = {"orderId": 1}
        result = _map_response(minimal)
        assert result.order_id == 1
        assert result.symbol == "UNKNOWN"
        assert result.orig_qty == "0"

    def test_missing_order_id_raises(self):
        with pytest.raises(BinanceAPIError, match="missing 'orderId'"):
            _map_response({"symbol": "BTCUSDT"})

    def test_dataclass_is_frozen(self):
        result = _map_response(SAMPLE_ORDER_RESPONSE)
        with pytest.raises(AttributeError):
            result.order_id = 999  # type: ignore[misc]
