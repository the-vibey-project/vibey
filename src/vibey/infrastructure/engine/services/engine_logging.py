# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
import logging
import sys
from collections.abc import Mapping, MutableMapping
from pathlib import Path
from typing import TYPE_CHECKING, Any

import structlog
from structlog.stdlib import BoundLogger, LoggerFactory, ProcessorFormatter

from vibey.domain.engine.models.log_plan import LogPlan
from vibey.infrastructure.engine.services.credential_redactor import CredentialRedactor
from vibey.infrastructure.engine.services.interfaces.engine_logging_interface import (
    EngineLoggingInterface,
)

if TYPE_CHECKING:
    from vibey.infrastructure.engine.services.correlation_log_context import CorrelationLogContext


class EngineLogging(EngineLoggingInterface):
    """structlog configuration with separate transports.

    Three sinks, so one operator's need does not crowd out another's:

    1. **Human console** -- stderr, ``ConsoleRenderer``, for someone watching.
    2. **JSON console** -- stderr, one object per line (``transport=console_json``),
       for whatever is capturing the process.
    3. **Optional file** -- ``--log-file``, JSON lines, *in addition to* the
       console rather than instead of it.

    Every payload passes through ``ledger.redact``, the same redactor the event
    ledger uses: a secret must not be safe in one sink and leaked in another.

    The per-project event ledger is a different thing entirely -- it is durable
    domain history, not diagnostics. This module never writes to it.
    """

    _THIRD_PARTY_LOGGERS = ("asyncpg", "asyncio", "httpx", "httpcore", "urllib3", "textual")

    CORRELATION_LOG_FIELD = "correlation_id"

    @staticmethod
    def _redact_processor(
        _logger: object, _method_name: str, event_dict: MutableMapping[str, Any]
    ) -> Mapping[str, Any]:
        return CredentialRedactor.redact_payload(dict(event_dict))

    @staticmethod
    def _tagged_json(transport: str) -> Any:
        def render(logger: Any, method_name: str, event_dict: MutableMapping[str, Any]) -> str:
            payload = dict(event_dict)
            payload.setdefault("transport", transport)
            return str(structlog.processors.JSONRenderer()(logger, method_name, payload))

        return render

    @staticmethod
    def configure_logging(
        plan: LogPlan,
        *,
        log_file: Path | None = None,
        human_console: bool = True,
    ) -> None:
        """Install the console handlers and, optionally, a file handler.

        ``human_console=False`` when the Textual dashboard owns the TTY -- a
        ConsoleRenderer writing to stderr underneath a full-screen app corrupts
        the display.
        """
        level_value = getattr(logging, plan.level, logging.INFO)

        shared: list[Any] = [
            structlog.contextvars.merge_contextvars,
            structlog.stdlib.add_logger_name,
            structlog.stdlib.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            EngineLogging._redact_processor,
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

        if human_console:
            human = logging.StreamHandler(sys.stderr)
            human.setLevel(level_value)
            human.setFormatter(
                ProcessorFormatter(
                    processor=structlog.dev.ConsoleRenderer(),
                    foreign_pre_chain=shared,
                )
            )
            root.addHandler(human)

        json_console = logging.StreamHandler(sys.stderr)
        json_console.setLevel(level_value)
        json_console.setFormatter(
            ProcessorFormatter(
                processor=EngineLogging._tagged_json("console_json"),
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
                    processor=EngineLogging._tagged_json("file"),
                    foreign_pre_chain=shared,
                )
            )
            root.addHandler(file_handler)

        EngineLogging.apply_third_party_level(plan)

    @staticmethod
    def apply_third_party_level(plan: LogPlan) -> None:
        """Raise third-party loggers' floor unless -dd asked for them.

        Raising the floor rather than removing their handlers keeps a genuine
        library error visible at any verbosity.
        """
        level_value = getattr(logging, plan.level, logging.INFO)
        target = level_value if plan.include_third_party else max(level_value, logging.WARNING)
        for name in EngineLogging._THIRD_PARTY_LOGGERS:
            logging.getLogger(name).setLevel(target)

    @staticmethod
    def get_logger(**initial_context: Any) -> BoundLogger:
        logger: BoundLogger = structlog.get_logger(**initial_context)
        return logger

    @classmethod
    @functools.cache
    def _conforms(cls) -> CorrelationLogContext:
        from vibey.infrastructure.engine.services.correlation_log_context import (
            CorrelationLogContext,
        )

        return CorrelationLogContext()
