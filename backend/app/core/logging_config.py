"""Structured logging configuration."""
from __future__ import annotations

import logging
import sys


def setup_logging(debug: bool = False) -> None:
    """Configure consistent application logging."""
    level = logging.DEBUG if debug else logging.INFO
    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(formatter)

    root = logging.getLogger()
    root.setLevel(level)
    if not root.handlers:
        root.addHandler(handler)
    else:
        for h in root.handlers:
            h.setFormatter(formatter)

    logging.getLogger("uvicorn.access").setLevel(logging.INFO)
    logging.getLogger("matplotlib").setLevel(logging.WARNING)
