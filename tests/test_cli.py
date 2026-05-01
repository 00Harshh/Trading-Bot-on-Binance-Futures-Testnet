"""Tests for CLI — uses Click's CliRunner with mocked API calls."""

from __future__ import annotations

from unittest.mock import patch

import httpx
import pytest
from click.testing import CliRunner

from bot.exceptions import BinanceAPIError
from bot.orders import OrderResult
from cli import main


@pytest.fixture()
def runner() -> CliRunner:
    return CliRunner()


MOCK_RESULT = OrderResult(
    order_id=12345,
    symbol="BTCUSDT",
    side="BUY",
    type="MARKET",
    status="FILLED",
    orig_qty="0.001",
    executed_qty="0.001",
    avg_price="43210.50",
    time_in_force="GTC",
)


class TestPlaceOrderCommand:
    @patch("cli.place_order", return_value=MOCK_RESULT)
    @patch("cli.BinanceClient.from_env")
    def test_market_order_success(self, mock_env, mock_place, runner: CliRunner):
        mock_env.return_value.__enter__ = lambda s: s
        mock_env.return_value.__exit__ = lambda s, *a: None

        result = runner.invoke(main, [
            "place-order",
            "--symbol", "BTCUSDT",
            "--side", "BUY",
            "--type", "MARKET",
            "--quantity", "0.001",
        ])
        assert result.exit_code == 0
        assert "Order placed successfully" in result.output
        assert "12345" in result.output

    def test_validation_error_exits_1(self, runner: CliRunner):
        result = runner.invoke(main, [
            "place-order",
            "--symbol", "",
            "--side", "BUY",
            "--type", "MARKET",
            "--quantity", "0.001",
        ])
        assert result.exit_code == 1
        assert "VALIDATION ERROR" in result.output

    def test_missing_price_for_limit_exits_1(self, runner: CliRunner):
        result = runner.invoke(main, [
            "place-order",
            "--symbol", "BTCUSDT",
            "--side", "BUY",
            "--type", "LIMIT",
            "--quantity", "0.001",
        ])
        assert result.exit_code == 1
        assert "required for LIMIT" in result.output

    def test_invalid_quantity_exits_1(self, runner: CliRunner):
        result = runner.invoke(main, [
            "place-order",
            "--symbol", "BTCUSDT",
            "--side", "BUY",
            "--type", "MARKET",
            "--quantity", "-5",
        ])
        assert result.exit_code == 1
        assert "VALIDATION ERROR" in result.output

    @patch("cli.BinanceClient.from_env")
    def test_api_error_exits_1(self, mock_env, runner: CliRunner):
        mock_client = mock_env.return_value
        mock_client.__enter__ = lambda s: s
        mock_client.__exit__ = lambda s, *a: None

        with patch("cli.place_order", side_effect=BinanceAPIError(-2015, "Invalid key")):
            result = runner.invoke(main, [
                "place-order",
                "--symbol", "BTCUSDT",
                "--side", "BUY",
                "--type", "MARKET",
                "--quantity", "0.001",
            ])
        assert result.exit_code == 1
        assert "API ERROR" in result.output
        assert "-2015" in result.output

    def test_config_error_exits_1(self, runner: CliRunner, monkeypatch: pytest.MonkeyPatch):
        monkeypatch.delenv("BINANCE_API_KEY", raising=False)
        monkeypatch.delenv("BINANCE_API_SECRET", raising=False)
        # Clear any cached .env values
        monkeypatch.setattr("os.path.exists", lambda p: False if ".env" in str(p) else True)

        result = runner.invoke(main, [
            "place-order",
            "--symbol", "BTCUSDT",
            "--side", "BUY",
            "--type", "MARKET",
            "--quantity", "0.001",
        ])
        assert result.exit_code == 1

    @patch("cli.BinanceClient.from_env")
    def test_market_order_shows_no_price_label(self, mock_env, runner: CliRunner):
        mock_client = mock_env.return_value
        mock_client.__enter__ = lambda s: s
        mock_client.__exit__ = lambda s, *a: None

        with patch("cli.place_order", return_value=MOCK_RESULT):
            result = runner.invoke(main, [
                "place-order",
                "--symbol", "BTCUSDT",
                "--side", "BUY",
                "--type", "MARKET",
                "--quantity", "0.001",
            ])
        assert "MARKET (no price)" in result.output

    def test_help_output(self, runner: CliRunner):
        result = runner.invoke(main, ["place-order", "--help"])
        assert result.exit_code == 0
        assert "--symbol" in result.output
        assert "--side" in result.output
        assert "--quantity" in result.output
