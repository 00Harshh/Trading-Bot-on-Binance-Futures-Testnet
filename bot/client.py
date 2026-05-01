"""Binance Futures Testnet REST client.

Handles authentication (HMAC-SHA256 signing), request dispatch, and
structured error handling.  All HTTP traffic is logged at DEBUG level.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import random
import time
import uuid
from typing import Any, Callable
from urllib.parse import urlencode

import httpx
from dotenv import load_dotenv

from bot.exceptions import BinanceAPIError

logger = logging.getLogger(__name__)


class BinanceClient:
    """Low-level REST client for Binance USDT-M Futures Testnet.

    Args:
        api_key: Binance API key.
        api_secret: Binance API secret.
        base_url: Base URL for the Futures API.
    """

    DEFAULT_BASE_URL = "https://testnet.binancefuture.com"
    RECV_WINDOW = 5000

    def __init__(
        self,
        api_key: str,
        api_secret: str,
        base_url: str = DEFAULT_BASE_URL,
        max_retries: int = 3,
    ) -> None:
        self.api_key = api_key
        self._api_secret = api_secret
        self.base_url = base_url.rstrip("/")
        self._max_retries = max_retries
        self._http = httpx.Client(
            base_url=self.base_url,
            headers={"X-MBX-APIKEY": self.api_key},
            timeout=10.0,
        )
        key_preview = (
            f"{self.api_key[:4]}...{self.api_key[-4:]}"
            if len(self.api_key) > 8
            else "***"
        )
        logger.debug(
            "BinanceClient initialised — base_url=%s, api_key=%s, max_retries=%d",
            self.base_url,
            key_preview,
            self._max_retries,
        )

    def __enter__(self) -> BinanceClient:
        return self

    def __exit__(self, *args: object) -> None:
        self.close()

    def close(self) -> None:
        """Close the underlying HTTP client and release resources."""
        self._http.close()

    # ------------------------------------------------------------------
    # Authentication
    # ------------------------------------------------------------------

    def _sign(self, params: dict[str, Any]) -> str:
        """Compute HMAC-SHA256 signature and inject timestamp + recvWindow.

        Modifies *params* in-place by adding ``timestamp``, ``recvWindow``,
        and ``signature`` keys.  Timestamp is generated fresh on every call.

        Returns:
            The hex-encoded signature string.
        """
        params["timestamp"] = int(time.time() * 1000)
        params["recvWindow"] = self.RECV_WINDOW
        query_string = urlencode(params)
        signature = hmac.new(
            self._api_secret.encode("utf-8"),
            query_string.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        params["signature"] = signature
        return signature

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _sanitize_params(params: dict[str, Any]) -> dict[str, Any]:
        """Return a copy of *params* with sensitive fields masked."""
        masked = dict(params)
        for key in ("signature", "apiSecret", "secretKey"):
            if key in masked:
                masked[key] = "***"
        return masked

    def _handle_response(
        self, response: httpx.Response, request_id: str,
    ) -> dict[str, Any]:
        """Validate HTTP status and Binance-level error codes.

        Raises:
            BinanceAPIError: On non-2xx HTTP status, negative ``code`` in
                JSON body, or un-parseable response body.
        """
        body_preview = response.text[:500] if response.text else "(empty)"
        logger.debug(
            "[%s] Response status=%d body=%s",
            request_id, response.status_code, body_preview,
        )

        # --- Non-2xx HTTP status ---
        if not response.is_success:
            try:
                data = response.json()
                code = data.get("code", response.status_code)
                msg = data.get("msg", response.text)
            except (json.JSONDecodeError, ValueError):
                code = response.status_code
                msg = response.text
            logger.error(
                "[%s] API error — code=%s msg=%s", request_id, code, msg,
            )
            raise BinanceAPIError(code=code, msg=msg)

        # --- 2xx but body may not be JSON (e.g. maintenance page) ---
        try:
            data: dict[str, Any] = response.json()
        except (json.JSONDecodeError, ValueError) as exc:
            logger.error(
                "[%s] Failed to decode JSON from 200 response: %s",
                request_id, body_preview,
            )
            raise BinanceAPIError(
                code=-1,
                msg=f"Invalid JSON in response: {body_preview}",
            ) from exc

        # --- Binance hidden error: 200 with negative code ---
        if (
            isinstance(data, dict)
            and isinstance(data.get("code"), int)
            and data["code"] < 0
        ):
            logger.error(
                "[%s] Hidden API error — code=%s msg=%s",
                request_id, data["code"], data.get("msg"),
            )
            raise BinanceAPIError(
                code=data["code"], msg=data.get("msg", "Unknown error"),
            )

        return data

    # ------------------------------------------------------------------
    # Public HTTP methods
    # ------------------------------------------------------------------

    def _with_retry(
        self, fn: Callable[[], dict[str, Any]], request_id: str,
    ) -> dict[str, Any]:
        """Execute *fn* with exponential backoff on transient failures.

        Retries on:
            - ``httpx.TimeoutException``
            - ``BinanceAPIError`` with HTTP 5xx codes (≥500)

        Non-retryable errors (4xx, validation) are raised immediately.

        Args:
            fn: Zero-arg callable that performs the HTTP request.
            request_id: Correlation ID for log lines.

        Returns:
            Parsed JSON response dict from the successful attempt.
        """
        last_exc: Exception | None = None
        for attempt in range(1, self._max_retries + 1):
            try:
                return fn()
            except httpx.TimeoutException as exc:
                last_exc = exc
                logger.warning(
                    "[%s] Timeout on attempt %d/%d — %s",
                    request_id, attempt, self._max_retries, exc,
                )
            except BinanceAPIError as exc:
                if exc.code < 500:
                    raise  # 4xx errors are not retryable
                last_exc = exc
                logger.warning(
                    "[%s] Server error %d on attempt %d/%d — %s",
                    request_id, exc.code, attempt, self._max_retries, exc.msg,
                )

            if attempt < self._max_retries:
                delay = (2 ** attempt) + random.uniform(0, 1)
                logger.debug(
                    "[%s] Retrying in %.2fs...", request_id, delay,
                )
                time.sleep(delay)

        # All retries exhausted
        logger.error(
            "[%s] All %d retry attempts exhausted", request_id, self._max_retries,
        )
        raise last_exc  # type: ignore[misc]

    def get(
        self, endpoint: str, params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Send a signed GET request with automatic retry on transient failures.

        Args:
            endpoint: API path, e.g. ``/fapi/v1/order``.
            params: Query parameters (will be signed).

        Returns:
            Parsed JSON response as a dict.
        """
        params = dict(params) if params else {}
        request_id = uuid.uuid4().hex[:8]

        def _do_request() -> dict[str, Any]:
            # Re-sign on each attempt (fresh timestamp)
            params.pop("timestamp", None)
            params.pop("recvWindow", None)
            params.pop("signature", None)
            self._sign(params)
            full_url = f"{self.base_url}{endpoint}"
            logger.debug(
                "[%s] GET %s params=%s",
                request_id, full_url, self._sanitize_params(params),
            )
            response = self._http.get(endpoint, params=params)
            return self._handle_response(response, request_id)

        return self._with_retry(_do_request, request_id)

    def post(
        self, endpoint: str, params: dict[str, Any],
    ) -> dict[str, Any]:
        """Send a signed POST request with automatic retry on transient failures.

        Uses ``data=`` (form body) instead of ``params=`` (query string)
        to avoid URL-length limits behind proxies and WAFs.

        Args:
            endpoint: API path, e.g. ``/fapi/v1/order``.
            params: Form parameters (will be signed).

        Returns:
            Parsed JSON response as a dict.
        """
        params = dict(params)
        request_id = uuid.uuid4().hex[:8]

        def _do_request() -> dict[str, Any]:
            # Re-sign on each attempt (fresh timestamp)
            params.pop("timestamp", None)
            params.pop("recvWindow", None)
            params.pop("signature", None)
            self._sign(params)
            full_url = f"{self.base_url}{endpoint}"
            logger.debug(
                "[%s] POST %s params=%s",
                request_id, full_url, self._sanitize_params(params),
            )
            response = self._http.post(endpoint, data=params)
            return self._handle_response(response, request_id)

        return self._with_retry(_do_request, request_id)

    # ------------------------------------------------------------------
    # Factory
    # ------------------------------------------------------------------

    @classmethod
    def from_env(cls) -> BinanceClient:
        """Create a client using environment variables.

        Reads ``BINANCE_API_KEY``, ``BINANCE_API_SECRET``, and optionally
        ``BINANCE_BASE_URL`` from the environment (supports ``.env`` files).

        Raises:
            RuntimeError: If required env vars are missing.
        """
        load_dotenv()

        api_key = os.getenv("BINANCE_API_KEY")
        api_secret = os.getenv("BINANCE_API_SECRET")
        base_url = os.getenv("BINANCE_BASE_URL", cls.DEFAULT_BASE_URL)

        if not api_key:
            raise RuntimeError(
                "BINANCE_API_KEY not set in environment. "
                "Copy .env.example to .env and fill in your testnet credentials."
            )
        if not api_secret:
            raise RuntimeError(
                "BINANCE_API_SECRET not set in environment. "
                "Copy .env.example to .env and fill in your testnet credentials."
            )

        return cls(api_key=api_key, api_secret=api_secret, base_url=base_url)
