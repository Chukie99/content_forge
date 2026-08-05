"""
ContentForge Logging Module

Centralized logging configuration for the application.
All modules should import and use get_logger(__name__) for consistent logging.

Usage:
    from core.logger import get_logger
    logger = get_logger(__name__)
    logger.info("Something happened")
    logger.error("Something failed", exc_info=True)
"""

import logging
import sys
from pathlib import Path

LOG_DIR = Path(__file__).parent.parent / "logs"
APP_NAME = "ContentForge"


def setup_logging(level: int = logging.INFO) -> None:
    """Configure application-wide logging with console and file handlers."""
    LOG_DIR.mkdir(exist_ok=True)

    root_logger = logging.getLogger(APP_NAME)
    root_logger.setLevel(level)

    if root_logger.handlers:
        return

    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(level)
    console_handler.setFormatter(formatter)
    root_logger.addHandler(console_handler)

    file_handler = logging.FileHandler(
        LOG_DIR / "contentforge.log",
        encoding="utf-8",
        mode="a",
    )
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(formatter)
    root_logger.addHandler(file_handler)


def get_logger(name: str) -> logging.Logger:
    """Get a child logger under the ContentForge namespace."""
    setup_logging()
    return logging.getLogger(f"{APP_NAME}.{name}")
