# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `LogExceptionContext` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

import logging
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class LogExceptionContextInterface(Protocol):
    @staticmethod
    def log_exception_context(
        logger: logging.Logger, exc: BaseException, operation: str, **context: Any
    ) -> None: ...
