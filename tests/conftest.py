"""Shared pytest fixtures."""

from __future__ import annotations

import pytest

from bot.client import BinanceClient


@pytest.fixture()
def client() -> BinanceClient:
    """Create a BinanceClient pointing at a dummy base URL."""
    return BinanceClient(
        api_key="test_api_key_1234567890",
        api_secret="test_api_secret_1234567890",
        base_url="https://testnet.binancefuture.com",
    )


SAMPLE_ORDER_RESPONSE: dict = {
    "orderId": 123456789,
    "symbol": "BTCUSDT",
    "side": "BUY",
    "type": "MARKET",
    "status": "FILLED",
    "origQty": "0.001",
    "executedQty": "0.001",
    "avgPrice": "43210.50",
    "timeInForce": "GTC",
    "clientOrderId": "test123",
    "updateTime": 1700000000000,
}
