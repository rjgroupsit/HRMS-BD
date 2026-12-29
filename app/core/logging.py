"""Centralized console logging configuration."""

import logging
import sys

from app.core.config import settings

LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"


def _resolve_log_level(level_name: str) -> int:
    """Map a configured level name safely to a standard logging level."""
    numeric_level = getattr(logging, level_name.upper(), None)
    return numeric_level if isinstance(numeric_level, int) else logging.INFO


def setup_logging() -> logging.Logger:
    """Configure root and application console logging without duplicate handlers."""
    level = _resolve_log_level(settings.LOG_LEVEL)
    root_logger = logging.getLogger()
    root_logger.setLevel(level)

    if not root_logger.handlers:
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(level)
        console_handler.setFormatter(logging.Formatter(fmt=LOG_FORMAT, datefmt=DATE_FORMAT))
        root_logger.addHandler(console_handler)
    else:
        for handler in root_logger.handlers:
            handler.setLevel(level)

    app_logger = logging.getLogger("hrms")
    app_logger.setLevel(level)
    return app_logger


def get_logger(name: str = "hrms") -> logging.Logger:
    """Return a reusable application logger.

    Callers must never pass passwords, JWTs, or sensitive payloads to log calls.
    """
    logger = logging.getLogger(name)
    logger.setLevel(_resolve_log_level(settings.LOG_LEVEL))
    return logger
