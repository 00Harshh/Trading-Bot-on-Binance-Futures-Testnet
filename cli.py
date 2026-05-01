"""CLI entry point for the Binance Futures Testnet trading bot.

Usage:
    python cli.py place-order --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001
"""

from __future__ import annotations

import logging
import sys

import click
import httpx

from bot.exceptions import BinanceAPIError, ValidationError
from bot.client import BinanceClient
from bot.logging_config import setup_logging
from bot.orders import OrderResult, place_order
from bot.validators import (
    validate_order_type,
    validate_price,
    validate_quantity,
    validate_side,
    validate_symbol,
)

logger = logging.getLogger(__name__)


# ──────────────────────────────────────────────────────────────────────
# Display helpers
# ──────────────────────────────────────────────────────────────────────

def _print_order_summary(
    symbol: str,
    side: str,
    order_type: str,
    quantity: str,
    price: str | None,
) -> None:
    """Print a bordered order summary box to the console."""
    if order_type == "MARKET":
        price_display = "MARKET (no price)"
    else:
        price_display = price if price else "N/A"

    lines = [
        "ORDER SUMMARY",
        f"Symbol   : {symbol}",
        f"Side     : {side}",
        f"Type     : {order_type}",
        f"Quantity : {quantity}",
        f"Price    : {price_display}",
    ]
    width = max(len(line) for line in lines) + 4
    top = "┌" + "─" * width + "┐"
    bottom = "└" + "─" * width + "┘"
    click.echo(top)
    for line in lines:
        click.echo(f"│  {line:<{width - 2}}│")
    click.echo(bottom)


def _print_result_table(result: OrderResult) -> None:
    """Print a bordered result table after successful order placement."""
    click.echo(click.style("\n✓ Order placed successfully", fg="green", bold=True))
    rows = [
        ("Order ID", str(result.order_id)),
        ("Symbol", result.symbol),
        ("Side", result.side),
        ("Type", result.type),
        ("Status", result.status),
        ("Orig Qty", result.orig_qty),
        ("Executed Qty", result.executed_qty),
        ("Avg Price", result.avg_price),
        ("Time In Force", result.time_in_force or "—"),
    ]
    col1_width = max(len(" Field"), max(len(r[0]) for r in rows)) + 2
    col2_width = max(len(" Value"), max(len(r[1]) for r in rows)) + 2
    sep = f"├{'─' * col1_width}┼{'─' * col2_width}┤"
    top = f"┌{'─' * col1_width}┬{'─' * col2_width}┐"
    bottom = f"└{'─' * col1_width}┴{'─' * col2_width}┘"

    click.echo(top)
    click.echo(f"│{'Field':<{col1_width}}│{'Value':<{col2_width}}│")
    click.echo(sep)
    for field, value in rows:
        click.echo(f"│{' ' + field:<{col1_width}}│{' ' + value:<{col2_width}}│")
    click.echo(bottom)


# ──────────────────────────────────────────────────────────────────────
# CLI group & commands
# ──────────────────────────────────────────────────────────────────────

@click.group()
def main() -> None:
    """Binance Futures Testnet Trading Bot CLI."""


@main.command("place-order")
@click.option(
    "--symbol", required=True, type=str,
    help="Trading pair, e.g. BTCUSDT, ETHUSDT.",
)
@click.option(
    "--side", required=True, type=str,
    help="Order side: BUY or SELL.",
)
@click.option(
    "--type", "order_type", required=True, type=str,
    help="Order type: MARKET or LIMIT.",
)
@click.option(
    "--quantity", required=True, type=str,
    help="Order quantity as a string, e.g. 0.001.",
)
@click.option(
    "--price", default=None, type=str,
    help="Limit price (required for LIMIT orders, ignored for MARKET).",
)
def place_order_cmd(
    symbol: str,
    side: str,
    order_type: str,
    quantity: str,
    price: str | None,
) -> None:
    """Place an order on Binance Futures Testnet."""
    # 1. Initialise logging
    setup_logging()

    # 2. Validate all inputs
    try:
        symbol = validate_symbol(symbol)
        side = validate_side(side)
        order_type = validate_order_type(order_type)
        quantity = validate_quantity(quantity)
        price = validate_price(price, order_type)
    except ValidationError as exc:
        logger.warning("Validation failed: %s", exc)
        click.echo(click.style(f"[VALIDATION ERROR] {exc}", fg="red"))
        sys.exit(1)

    # 3. Print summary BEFORE any API call
    _print_order_summary(symbol, side, order_type, quantity, price)

    # 4. Place the order
    try:
        with BinanceClient.from_env() as client:
            result = place_order(client, symbol, side, order_type, quantity, price)
    except BinanceAPIError as exc:
        logger.error("API error — code=%s msg=%s", exc.code, exc.msg)
        click.echo(click.style(f"[API ERROR] Code {exc.code}: {exc.msg}", fg="red"))
        sys.exit(1)
    except httpx.TimeoutException as exc:
        logger.error("Request timed out — %s", exc)
        click.echo(click.style(
            f"[TIMEOUT ERROR] Request timed out. Check your network and try again: {exc}",
            fg="red",
        ))
        sys.exit(1)
    except httpx.RequestError as exc:
        logger.error("Network error — %s: %s", type(exc).__name__, exc)
        click.echo(click.style(
            f"[NETWORK ERROR] {type(exc).__name__}: {exc}", fg="red",
        ))
        sys.exit(1)
    except RuntimeError as exc:
        # Covers missing env-var errors from BinanceClient.from_env()
        logger.error("Config error — %s", exc)
        click.echo(click.style(f"[CONFIG ERROR] {exc}", fg="red"))
        sys.exit(1)

    # 5. Print success table with ALL OrderResult fields
    _print_result_table(result)


if __name__ == "__main__":
    main()
