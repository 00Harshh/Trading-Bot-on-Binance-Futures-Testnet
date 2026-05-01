"""Custom exception types for the trading bot.

Centralised here to avoid circular imports and to give the CLI
distinct exception classes for each failure category.
"""


class ValidationError(Exception):
    """Raised when user input fails validation.

    Kept separate from ``ValueError`` so the CLI can distinguish between
    expected validation failures and unexpected programming errors.
    """


class BinanceAPIError(Exception):
    """Raised when the Binance API returns an error response.

    Attributes:
        code: Numeric error code from Binance (negative integer).
        msg:  Human-readable error message from Binance.
    """

    def __init__(self, code: int, msg: str) -> None:
        self.code = code
        self.msg = msg
        super().__init__(f"Binance API error {code}: {msg}")
