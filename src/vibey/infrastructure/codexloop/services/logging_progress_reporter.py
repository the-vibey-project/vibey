# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""ProgressReporter — log-based adapter for operator-visible run events."""

from __future__ import annotations

from vibey.application.runners.services.interfaces.logger_interface import LoggerInterface
from vibey.infrastructure.codexloop.services.interfaces.logging_progress_reporter_interface import (
    LoggingProgressReporterInterface,
)
from vibey.infrastructure.codexloop.services.structlog_app_logger import StructlogAppLogger


class LoggingProgressReporter(LoggingProgressReporterInterface):
    def __init__(self, logger: LoggerInterface | None = None) -> None:
        self._logger: LoggerInterface = logger if logger is not None else StructlogAppLogger()

    def report(self, event: str, **detail: object) -> None:
        self._logger.info(event, **detail)
