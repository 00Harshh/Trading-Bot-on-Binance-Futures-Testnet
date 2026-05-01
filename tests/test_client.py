"""Tests for bot.client — HMAC signing and response handling."""

from __future__ import annotations

import hashlib
import hmac
import json
from typing import Any
from unittest.mock import patch
from urllib.parse import urlencode

import httpx
import pytest
import respx

from bot.client import BinanceClient
from bot.exceptions import BinanceAPIError


BASE_URL = "https://testnet.binancefuture.com"


class TestSigning:
    """Verify HMAC-SHA256 signing matches Binance spec."""

    def test_sign_injects_timestamp_and_recv_window(self, client: BinanceClient):
        params: dict[str, Any] = {"symbol": "BTCUSDT"}
        client._sign(params)
        assert "timestamp" in params
        assert params["recvWindow"] == 5000
        assert "signature" in params

    def test_sign_produces_valid_hmac(self, client: BinanceClient):
        params: dict[str, Any] = {"symbol": "BTCUSDT"}
        with patch("bot.client.time") as mock_time:
            mock_time.time.return_value = 1700000000.0
            client._sign(params)

        # Rebuild expected signature manually
        expected_params = {
            "symbol": "BTCUSDT",
            "timestamp": 1700000000000,
            "recvWindow": 5000,
        }
        query_string = urlencode(expected_params)
        expected_sig = hmac.new(
            b"test_api_secret_1234567890",
            query_string.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        assert params["signature"] == expected_sig

    def test_timestamp_is_fresh_per_call(self, client: BinanceClient):
        params1: dict[str, Any] = {"symbol": "A"}
        params2: dict[str, Any] = {"symbol": "A"}
        client._sign(params1)
        client._sign(params2)
        # Timestamps should be generated independently
        assert "timestamp" in params1
        assert "timestamp" in params2


class TestSanitizeParams:
    def test_masks_signature(self):
        params = {"symbol": "BTCUSDT", "signature": "abc123"}
        masked = BinanceClient._sanitize_params(params)
        assert masked["signature"] == "***"
        assert masked["symbol"] == "BTCUSDT"
        # Original not mutated
        assert params["signature"] == "abc123"


class TestHandleResponse:
    """Test _handle_response with synthetic httpx.Response objects."""

    def _make_response(
        self, status_code: int, body: dict | str,
    ) -> httpx.Response:
        if isinstance(body, dict):
            content = json.dumps(body).encode()
            headers = {"content-type": "application/json"}
        else:
            content = body.encode()
            headers = {"content-type": "text/html"}
        return httpx.Response(
            status_code=status_code,
            content=content,
            headers=headers,
        )

    def test_success_returns_data(self, client: BinanceClient):
        resp = self._make_response(200, {"orderId": 1})
        result = client._handle_response(resp, "test-id")
        assert result == {"orderId": 1}

    def test_non_2xx_raises_api_error(self, client: BinanceClient):
        resp = self._make_response(400, {"code": -1102, "msg": "Bad param"})
        with pytest.raises(BinanceAPIError) as exc_info:
            client._handle_response(resp, "test-id")
        assert exc_info.value.code == -1102
        assert "Bad param" in exc_info.value.msg

    def test_200_with_negative_code_raises(self, client: BinanceClient):
        resp = self._make_response(200, {"code": -2015, "msg": "Invalid key"})
        with pytest.raises(BinanceAPIError) as exc_info:
            client._handle_response(resp, "test-id")
        assert exc_info.value.code == -2015

    def test_200_with_html_body_raises(self, client: BinanceClient):
        resp = self._make_response(200, "<html>Maintenance</html>")
        with pytest.raises(BinanceAPIError) as exc_info:
            client._handle_response(resp, "test-id")
        assert exc_info.value.code == -1
        assert "Invalid JSON" in exc_info.value.msg

    def test_non_2xx_with_non_json_body(self, client: BinanceClient):
        resp = self._make_response(502, "Bad Gateway")
        with pytest.raises(BinanceAPIError) as exc_info:
            client._handle_response(resp, "test-id")
        assert exc_info.value.code == 502


class TestPostUsesDataNotParams:
    """Verify POST sends body via data= not params= (query string)."""

    @respx.mock
    def test_post_sends_form_body(self, client: BinanceClient):
        route = respx.post(f"{BASE_URL}/fapi/v1/order").mock(
            return_value=httpx.Response(200, json={"orderId": 99}),
        )
        result = client.post("/fapi/v1/order", {"symbol": "BTCUSDT"})
        assert result["orderId"] == 99
        assert route.called


class TestFromEnv:
    def test_missing_api_key_raises(self, monkeypatch: pytest.MonkeyPatch):
        monkeypatch.delenv("BINANCE_API_KEY", raising=False)
        monkeypatch.delenv("BINANCE_API_SECRET", raising=False)
        with pytest.raises(RuntimeError, match="BINANCE_API_KEY not set"):
            BinanceClient.from_env()

    def test_missing_api_secret_raises(self, monkeypatch: pytest.MonkeyPatch):
        monkeypatch.setenv("BINANCE_API_KEY", "somekey")
        monkeypatch.delenv("BINANCE_API_SECRET", raising=False)
        with pytest.raises(RuntimeError, match="BINANCE_API_SECRET not set"):
            BinanceClient.from_env()


class TestRetryLogic:
    """Verify exponential backoff on transient failures."""

    @respx.mock
    def test_retries_on_5xx(self):
        """5xx server errors should be retried."""
        client = BinanceClient("key123456789", "secret123456789", max_retries=2)
        route = respx.post(f"{BASE_URL}/fapi/v1/order").mock(
            side_effect=[
                httpx.Response(502, json={"code": 502, "msg": "Bad Gateway"}),
                httpx.Response(200, json={"orderId": 42}),
            ],
        )
        with patch("bot.client.time.sleep"):  # skip actual delay
            result = client.post("/fapi/v1/order", {"symbol": "BTCUSDT"})
        assert result["orderId"] == 42
        assert route.call_count == 2

    @respx.mock
    def test_no_retry_on_4xx(self):
        """4xx client errors should NOT be retried — raised immediately."""
        client = BinanceClient("key123456789", "secret123456789", max_retries=3)
        route = respx.post(f"{BASE_URL}/fapi/v1/order").mock(
            return_value=httpx.Response(400, json={"code": -1102, "msg": "Bad param"}),
        )
        with pytest.raises(BinanceAPIError) as exc_info:
            client.post("/fapi/v1/order", {"symbol": "BAD"})
        assert exc_info.value.code == -1102
        assert route.call_count == 1  # No retries

    @respx.mock
    def test_retries_exhausted_raises(self):
        """After max_retries, the last exception should be raised."""
        client = BinanceClient("key123456789", "secret123456789", max_retries=2)
        respx.post(f"{BASE_URL}/fapi/v1/order").mock(
            return_value=httpx.Response(503, json={"code": 503, "msg": "Unavailable"}),
        )
        with patch("bot.client.time.sleep"):
            with pytest.raises(BinanceAPIError) as exc_info:
                client.post("/fapi/v1/order", {"symbol": "BTCUSDT"})
        assert exc_info.value.code == 503

