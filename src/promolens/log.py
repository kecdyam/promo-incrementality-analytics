"""Logging and step timing."""

from __future__ import annotations

import logging
import time
from collections.abc import Iterator
from contextlib import contextmanager


def configure(level: str = "INFO") -> None:
    logging.basicConfig(
        level=level, format="%(asctime)s %(levelname)-7s %(name)s | %(message)s", force=True
    )


@contextmanager
def step(logger: logging.Logger, name: str) -> Iterator[None]:
    start = time.perf_counter()
    logger.info("start  %s", name)
    try:
        yield
    except Exception:
        logger.exception("failed %s after %.1fs", name, time.perf_counter() - start)
        raise
    logger.info("done   %s (%.1fs)", name, time.perf_counter() - start)
