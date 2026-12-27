# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from typing import Any

from structlog.stdlib import BoundLogger

from vibey.application.runners.services.interfaces.logger_interface import LoggerInterface
from vibey.infrastructure.codexloop.services.interfaces.structlog_app_logger_interface import (
    StructlogAppLoggerInterface,
)
from vibey.infrastructure.codexloop.services.logging_support import LoggingSupport


class StructlogAppLogger(StructlogAppLoggerInterface):
    """Adapter satisfying :class:`vibey.application.runners.services.interfaces.logger_interface.LoggerInterface`."""

    def __init__(self, bound: BoundLogger | None = None, **context: Any) -> None:
        self._log: BoundLogger = (
            bound if bound is not None else LoggingSupport.get_logger(**context)
        )

    def bind(self, **kwargs: object) -> LoggerInterface:
        return StructlogAppLogger(self._log.bind(**kwargs))

    def debug(self, event: str, **kwargs: object) -> None:
        self._log.debug(event, **kwargs)

    def info(self, event: str, **kwargs: object) -> None:
        self._log.info(event, **kwargs)

    def warning(self, event: str, **kwargs: object) -> None:
        self._log.warning(event, **kwargs)

    def error(self, event: str, **kwargs: object) -> None:
        self._log.error(event, **kwargs)
