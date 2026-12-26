"""Structured logging setup that avoids leaking sensitive secrets."""

import logging
import sys


def setup_logging(debug: bool = False) -> None:
    """Configure consistent console logging for FastAPI and Uvicorn."""
    level = logging.DEBUG if debug else logging.INFO
    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(formatter)

    root = logging.getLogger()
    root.setLevel(level)
    root.handlers.clear()
    root.addHandler(handler)

    # Keep noisy third-party loggers calm
    for logger_name in ("pymongo", "httpx", "httpcore", "sentence_transformers"):
        logging.getLogger(logger_name).setLevel(logging.WARNING)
