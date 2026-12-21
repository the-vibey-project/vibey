# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `CorrelationFilter` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

import contextvars
import logging
from contextlib import AbstractContextManager
from typing import Protocol, runtime_checkable


@runtime_checkable
class CorrelationFilterInterface(Protocol):
    @staticmethod
    def get_correlation_id() -> str | None: ...

    @staticmethod
    def set_correlation_id(value: str | None) -> contextvars.Token[str | None]: ...

    @staticmethod
    def correlation_scope(
        correlation_id: str | None = ..., **fields: str | None
    ) -> AbstractContextManager[str]:
        """Push correlation context for the duration of the with-block."""
        ...

    def filter(self, record: logging.LogRecord) -> bool: ...
