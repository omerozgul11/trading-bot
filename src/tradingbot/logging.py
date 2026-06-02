"""Structured logging setup (ADR-006).

A single :func:`configure_logging` call wires ``structlog`` to emit either JSON (machine-queryable,
the default for runtime) or a colorized console renderer (handy for local dev). Get a bound logger
anywhere with :func:`get_logger`.
"""

from __future__ import annotations

import logging
import sys
from typing import cast

import structlog

_configured = False


def configure_logging(*, level: str = "INFO", json_logs: bool = True) -> None:
    """Idempotently configure structlog + stdlib logging.

    Args:
        level: Root log level name (e.g. ``"INFO"``).
        json_logs: Emit JSON lines if True, else a human-friendly console renderer.
    """
    global _configured

    numeric_level = getattr(logging, level.upper(), logging.INFO)

    logging.basicConfig(format="%(message)s", stream=sys.stdout, level=numeric_level)

    shared_processors: list[structlog.typing.Processor] = [
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
    ]

    renderer: structlog.typing.Processor = (
        structlog.processors.JSONRenderer()
        if json_logs
        else structlog.dev.ConsoleRenderer(colors=True)
    )

    structlog.configure(
        processors=[*shared_processors, renderer],
        wrapper_class=structlog.make_filtering_bound_logger(numeric_level),
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )
    _configured = True


def get_logger(name: str | None = None) -> structlog.stdlib.BoundLogger:
    """Return a bound logger, configuring defaults first if needed."""
    if not _configured:
        configure_logging()
    return cast(structlog.stdlib.BoundLogger, structlog.get_logger(name))
