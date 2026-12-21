# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import logging
from typing import Any

from vibey.infrastructure.bootstrap.services.interfaces.log_exception_context_interface import (
    LogExceptionContextInterface,
)
from vibey.infrastructure.bootstrap.services.masking import Masking


class LogExceptionContext(LogExceptionContextInterface):
    """Rich exception logger for except-blocks that swallow the exception."""

    @staticmethod
    def log_exception_context(
        logger: logging.Logger,
        exc: BaseException,
        operation: str,
        **context: Any,
    ) -> None:
        fields: dict[str, Any] = {
            "operation": operation,
            "exception_type": type(exc).__name__,
            "exception_message": str(exc)[:500],
        }
        for key, value in context.items():
            fields[key] = Masking._safe_repr(value)
        logger.exception("Exception in %s: %s", operation, exc, extra=fields)
