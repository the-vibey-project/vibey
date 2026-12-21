# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""ProgressReporter — log-based adapter for operator-visible run events."""

from __future__ import annotations

from vibey.application.codexloop.ports import Logger
from vibey.infrastructure.codexloop.logging import StructlogAppLogger


class LoggingProgressReporter:
    def __init__(self, logger: Logger | None = None) -> None:
        self._logger: Logger = logger if logger is not None else StructlogAppLogger()

    def report(self, event: str, **detail: object) -> None:
        self._logger.info(event, **detail)
