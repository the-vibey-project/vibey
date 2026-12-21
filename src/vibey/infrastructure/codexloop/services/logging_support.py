# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import logging
import sys
from collections.abc import MutableMapping
from pathlib import Path
from typing import Any

import structlog
from structlog.stdlib import BoundLogger, LoggerFactory, ProcessorFormatter

from vibey.domain.codexloop.models.log_plan import LogPlan
from vibey.infrastructure.codexloop.models.redaction_processor import RedactionProcessor
from vibey.infrastructure.codexloop.services.interfaces.logging_support_interface import (
    LoggingSupportInterface,
)


class LoggingSupport(LoggingSupportInterface):
    """structlog configuration: human console, optional JSON console, optional file."""

    @staticmethod
    def _json_renderer(
        logger: object, method_name: str, event_dict: MutableMapping[str, Any]
    ) -> str:
        rendered = structlog.processors.JSONRenderer()(logger, method_name, event_dict)
        return str(rendered)

    @staticmethod
    def configure_logging(
        *,
        level: str = "INFO",
        json_logs: bool = False,
        log_file: Path | None = None,
    ) -> None:
        """Install a human console handler, optional JSON console, and optional file."""
        level_value = getattr(logging, level.upper(), logging.INFO)
        shared: list[Any] = [
            structlog.contextvars.merge_contextvars,
            structlog.stdlib.add_logger_name,
            structlog.stdlib.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            RedactionProcessor(),
        ]

        structlog.configure(
            processors=[
                structlog.stdlib.filter_by_level,
                *shared,
                ProcessorFormatter.wrap_for_formatter,
            ],
            logger_factory=LoggerFactory(),
            wrapper_class=structlog.make_filtering_bound_logger(level_value),
            cache_logger_on_first_use=False,
        )

        root = logging.getLogger()
        root.handlers.clear()
        root.setLevel(level_value)

        human = logging.StreamHandler(sys.stderr)
        human.setLevel(level_value)
        human.setFormatter(
            ProcessorFormatter(
                processor=structlog.dev.ConsoleRenderer(),
                foreign_pre_chain=shared,
            )
        )
        root.addHandler(human)

        if json_logs:
            json_console = logging.StreamHandler(sys.stderr)
            json_console.setLevel(level_value)
            json_console.setFormatter(
                ProcessorFormatter(
                    processor=LoggingSupport._json_renderer,
                    foreign_pre_chain=shared,
                )
            )
            root.addHandler(json_console)

        if log_file is not None:
            log_file.parent.mkdir(parents=True, exist_ok=True)
            file_handler = logging.FileHandler(log_file, encoding="utf-8")
            file_handler.setLevel(level_value)
            file_handler.setFormatter(
                ProcessorFormatter(
                    processor=LoggingSupport._json_renderer,
                    foreign_pre_chain=shared,
                )
            )
            root.addHandler(file_handler)

    @staticmethod
    def get_logger(**initial_context: Any) -> BoundLogger:
        logger: BoundLogger = structlog.get_logger(**initial_context)
        return logger

    _THIRD_PARTY_LOGGERS = ("openai", "httpx", "httpcore", "anyio", "asyncio", "textual")

    @staticmethod
    def apply_third_party_level(plan: LogPlan) -> None:
        """Raise third-party loggers' floor unless -vv asked for them.

        Raising the floor rather than removing their handlers keeps a genuine
        library error visible at any verbosity.
        """
        level_value = getattr(logging, plan.level, logging.INFO)
        target = level_value if plan.include_third_party else max(level_value, logging.WARNING)
        for name in LoggingSupport._THIRD_PARTY_LOGGERS:
            logging.getLogger(name).setLevel(target)
