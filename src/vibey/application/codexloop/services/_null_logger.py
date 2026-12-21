# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from vibey.application.codexloop.services.interfaces.null_logger_interface import (
    NullLoggerInterface,
)


class _NullLogger(NullLoggerInterface):
    """Diagnostics are optional; a run must not require them to be wired."""

    def bind(self, **kwargs: object) -> _NullLogger:
        del kwargs
        return self

    def debug(self, event: str, **kwargs: object) -> None:
        del event, kwargs

    def info(self, event: str, **kwargs: object) -> None:
        del event, kwargs

    def warning(self, event: str, **kwargs: object) -> None:
        del event, kwargs

    def error(self, event: str, **kwargs: object) -> None:
        del event, kwargs
