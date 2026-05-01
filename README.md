# Binance Futures Testnet Trading Bot

A production-ready CLI trading bot for **Binance USDT-M Futures Testnet**. Built with raw REST calls (no SDK wrappers), HMAC-SHA256 authentication, structured logging with millisecond precision, and strict input validation using `decimal.Decimal`.

---

## Prerequisites

| Requirement | Version |
|-------------|---------|
| Python      | 3.11+   |
| pip         | latest  |

## Testnet Account Setup

1. Go to [Binance Futures Testnet](https://testnet.binancefuture.com/).
2. Log in with a GitHub account.
3. Navigate to **API Key** and generate a new key pair.
4. Copy the **API Key** and **API Secret** — you'll need them in the next section.

> **Note:** Testnet credentials are separate from your real Binance account. Funds are virtual.

---

## Installation

```bash
# 1. Clone the repository
git clone <repo-url>
cd trading_bot

# 2. Create a virtual environment (recommended)
python -m venv .venv
source .venv/bin/activate   # macOS / Linux
# .venv\Scripts\activate    # Windows

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure credentials
cp .env.example .env
# Edit .env and paste your testnet API key and secret
```

---

## Usage

All commands are run from the project root (`trading_bot/`).

### Place a MARKET BUY order

```bash
python cli.py place-order \
  --symbol BTCUSDT \
  --side BUY \
  --type MARKET \
  --quantity 0.001
```

### Place a LIMIT SELL order

```bash
python cli.py place-order \
  --symbol ETHUSDT \
  --side SELL \
  --type LIMIT \
  --quantity 0.01 \
  --price 4000.00
```

### Validation error example

```bash
# Missing price for a LIMIT order — will fail validation
python cli.py place-order \
  --symbol BTCUSDT \
  --side BUY \
  --type LIMIT \
  --quantity 0.001
```

Output:

```
[VALIDATION ERROR] Price is required for LIMIT orders.
```

### Successful MARKET output example

```
┌─────────────────────────────────┐
│  ORDER SUMMARY                  │
│  Symbol   : BTCUSDT             │
│  Side     : BUY                 │
│  Type     : MARKET              │
│  Quantity : 0.001               │
│  Price    : MARKET (no price)   │
└─────────────────────────────────┘

✓ Order placed successfully
┌────────────────┬──────────────────┐
│ Field          │ Value            │
├────────────────┼──────────────────┤
│ Order ID       │ 123456789        │
│ Symbol         │ BTCUSDT          │
│ Side           │ BUY              │
│ Type           │ MARKET           │
│ Status         │ FILLED           │
│ Orig Qty       │ 0.001            │
│ Executed Qty   │ 0.001            │
│ Avg Price      │ 43210.50         │
│ Time In Force  │ —                │
└────────────────┴──────────────────┘
```

---

## Running Tests

```bash
pytest tests/ -v
```

---

## Common Errors

### Invalid API Key

```
[API ERROR] Code -2015: Invalid API-key, IP, or permissions for action.
```

**Fix:** Verify your API key and secret in `.env`. Ensure you are using **Futures Testnet** keys, not Spot or mainnet keys. Regenerate keys at the [Binance Futures Testnet](https://testnet.binancefuture.com/) if needed.

### Insufficient Margin

```
[API ERROR] Code -2019: Margin is insufficient.
```

**Fix:** Your testnet account does not have enough USDT margin for the order size. Check your balance on the testnet web UI and reduce the order quantity.

### Timestamp Out of Sync

```
[API ERROR] Code -1021: Timestamp for this request was 1000ms ahead of the server's time.
```

**Fix:** Your system clock is drifting from Binance servers. Synchronise using NTP:

```bash
# macOS
sudo sntp -sS time.apple.com

# Linux
sudo ntpdate pool.ntp.org
```

The `recvWindow` is set to 5000 ms, so your clock must be within ~5 seconds.

### Network / Timeout Errors

```
[TIMEOUT ERROR] Request timed out. Check your network and try again.
[NETWORK ERROR] ConnectError: ...
```

**Fix:** Check your internet connection. The default timeout is 10 seconds. If you are behind a proxy, ensure `https://testnet.binancefuture.com` is reachable.

---

## Project Structure

```
trading_bot/
├── bot/
│   ├── __init__.py          # Package exports
│   ├── exceptions.py        # Custom exception types (ValidationError, BinanceAPIError)
│   ├── client.py            # BinanceClient — REST client with HMAC signing
│   ├── orders.py            # Order placement logic and OrderResult dataclass
│   ├── validators.py        # Input validation (symbol, side, type, qty, price)
│   └── logging_config.py    # Rotating file + console log setup
├── cli.py                   # Click CLI entry point
├── tests/
│   ├── conftest.py          # Shared fixtures
│   ├── test_validators.py   # Validator unit tests
│   ├── test_client.py       # Client unit tests with mocked HTTP
│   ├── test_orders.py       # Order logic tests
│   └── test_cli.py          # CLI integration tests with CliRunner
├── logs/
│   └── .gitkeep             # Keeps the empty logs/ dir in version control
├── .env.example             # Template for environment variables
├── .gitignore               # Git ignore rules
├── README.md                # This file
└── requirements.txt         # Pinned dependencies
```

### Module Responsibilities

| Module              | Role |
|---------------------|------|
| `bot/exceptions.py` | Custom exception types. `ValidationError` for input errors, `BinanceAPIError` for API failures. Centralised to avoid circular imports. |
| `bot/client.py`     | Low-level HTTP client. Signs requests with HMAC-SHA256, logs all traffic at `DEBUG` with request correlation IDs, raises `BinanceAPIError` on failures. |
| `bot/orders.py`     | Builds order parameters, calls the API via the client's public `post()` method, and maps the response to a frozen `OrderResult` dataclass. |
| `bot/validators.py` | Pure functions that validate and normalise CLI inputs using `decimal.Decimal`. Each raises `ValidationError` with a clear message. |
| `bot/logging_config.py` | Configures the root logger with a 5 MB rotating file handler (DEBUG) and an INFO-only console handler with millisecond precision. |
| `cli.py`            | User-facing CLI. Delegates all business logic to `bot.*` modules. Handles errors with color-coded messages and appropriate exit codes. |

---

## Assumptions

1. **Testnet only** — The default `BINANCE_BASE_URL` points to the Binance Futures Testnet (`https://testnet.binancefuture.com`). Do **not** use real Binance credentials without changing the base URL and understanding the risks.
2. **USDT-M Futures** — This bot uses the `/fapi/v1/order` endpoint for USDT-margined futures. It does not support Coin-M (`/dapi`) or Spot trading.
3. **Order types** — Only `MARKET` and `LIMIT` (with `GTC` time-in-force) are supported. Other types (STOP, TAKE_PROFIT, etc.) are not implemented.
4. **Quantity precision** — Validated to at most 8 decimal places (Binance's general maximum). For symbols requiring different precision, the bot would ideally query `/fapi/v1/exchangeInfo` to get the `stepSize` at startup.
5. **No position management** — This bot places individual orders. It does not track open positions, set stop-losses, or implement strategies.
6. **System clock** — The `recvWindow` is set to 5 000 ms. If your system clock drifts more than ~5 seconds from Binance servers, requests will be rejected. Use NTP to keep your clock accurate.
7. **Python 3.11+** — Uses `X | Y` union syntax and `from __future__ import annotations` for forward references.

---

## Security

- API secrets are **never** logged, printed, or included in exception messages.
- The `_sign()` method stores the secret as `_api_secret` (private by convention).
- Log output masks the `signature` parameter and only shows an API key prefix (`ABC...XYZ`).
- `.env` is in `.gitignore` — credentials are never committed.

---

## License

This project is provided as-is for evaluation purposes.
