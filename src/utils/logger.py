"""
src/utils/logger.py
--------------------
Centralized Loguru configuration. Import `get_logger()` anywhere in the
app to get a pre-configured, file + console logging logger instance.
"""
from __future__ import annotations

import sys
from pathlib import Path

from loguru import logger

from config import settings

_CONFIGURED = False


def configure_logging() -> None:
    """Configure Loguru sinks exactly once for the whole process."""
    global _CONFIGURED
    if _CONFIGURED:
        return

    logger.remove()  # remove default handler

    logger.add(
        sys.stderr,
        level=settings.LOG_LEVEL,
        colorize=True,
        format=(
            "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
            "<level>{level: <8}</level> | "
            "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - "
            "<level>{message}</level>"
        ),
    )

    log_file: Path = settings.LOG_DIR / "session_{time:YYYY-MM-DD}.log"
    logger.add(
        str(log_file),
        level="DEBUG",
        rotation=settings.LOG_ROTATION,
        retention=settings.LOG_RETENTION,
        encoding="utf-8",
        backtrace=True,
        diagnose=False,
        enqueue=True,
    )

    _CONFIGURED = True
    logger.info("Logging configured. Level={} Dir={}", settings.LOG_LEVEL, settings.LOG_DIR)


def get_logger():
    configure_logging()
    return logger
