# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from typing import Any

from vibey.infrastructure.engine.services.interfaces.null_app_logger_interface import (
    NullAppLoggerInterface,
)


class NullAppLogger(NullAppLoggerInterface):
    """The default, so nothing is obliged to configure logging to run."""

    def bind(self, **kwargs: Any) -> NullAppLogger:
        del kwargs
        return self

    def debug(self, event: str, **kwargs: Any) -> None:
        del event, kwargs

    def info(self, event: str, **kwargs: Any) -> None:
        del event, kwargs

    def warning(self, event: str, **kwargs: Any) -> None:
        del event, kwargs

    def error(self, event: str, **kwargs: Any) -> None:
        del event, kwargs
