"""Logging configuration for the trading bot.

Sets up rotating file and console handlers with standardised formatting.
Includes millisecond precision for production-grade audit trails.
"""

import logging
import os
from logging.handlers import RotatingFileHandler

logger = logging.getLogger(__name__)

LOG_FORMAT = "%(asctime)s.%(msecs)03d | %(levelname)-8s | %(name)s | %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"


def setup_logging(
    log_file: str = "logs/trading_bot.log",
    level: int = logging.DEBUG,
) -> None:
    """Configure root logger with rotating file handler and console handler.

    Args:
        log_file: Path to the log file. Parent directory is created if missing.
        level: Logging level for the file handler (console is always INFO).
    """
    # Ensure the logs directory exists
    log_dir = os.path.dirname(log_file)
    if log_dir:
        os.makedirs(log_dir, exist_ok=True)

    formatter = logging.Formatter(fmt=LOG_FORMAT, datefmt=DATE_FORMAT)

    # Rotating file handler — 5 MB per file, keep 3 backups
    file_handler = RotatingFileHandler(
        filename=log_file,
        maxBytes=5 * 1024 * 1024,
        backupCount=3,
        encoding="utf-8",
    )
    file_handler.setLevel(level)
    file_handler.setFormatter(formatter)

    # Console handler — INFO and above only (no DEBUG leaks to console)
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(formatter)

    # Apply to root logger (clear first to prevent duplicates on repeat calls)
    root_logger = logging.getLogger()
    root_logger.setLevel(level)
    root_logger.handlers.clear()
    root_logger.addHandler(file_handler)
    root_logger.addHandler(console_handler)

    logger.debug(
        "Logging initialised — file=%s, level=%s",
        log_file, logging.getLevelName(level),
    )
