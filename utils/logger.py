"""
PROSPA Logger
Structured, colour-coded logging for all modules.
"""

import logging
import sys
from pathlib import Path
from logging.handlers import RotatingFileHandler

from utils.config import LOG_DIR

_FMT = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
_DATE = "%H:%M:%S"

# ANSI colour codes
_COLOURS = {
    "DEBUG":    "\033[36m",
    "INFO":     "\033[32m",
    "WARNING":  "\033[33m",
    "ERROR":    "\033[31m",
    "CRITICAL": "\033[35m",
}
_RESET = "\033[0m"


class _ColourFormatter(logging.Formatter):
    def format(self, record):
        colour = _COLOURS.get(record.levelname, "")
        record.levelname = f"{colour}{record.levelname}{_RESET}"
        return super().format(record)


def get_logger(name: str) -> logging.Logger:
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger

    logger.setLevel(logging.DEBUG)

    # Console handler
    ch = logging.StreamHandler(sys.stdout)
    ch.setLevel(logging.DEBUG)
    ch.setFormatter(_ColourFormatter(_FMT, _DATE))
    logger.addHandler(ch)

    # File handler (rotates at 5 MB, keeps 3 backups)
    fh = RotatingFileHandler(
        LOG_DIR / "prospa.log",
        maxBytes=5 * 1024 * 1024,
        backupCount=3,
        encoding="utf-8",
    )
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(logging.Formatter(_FMT, _DATE))
    logger.addHandler(fh)

    return logger
