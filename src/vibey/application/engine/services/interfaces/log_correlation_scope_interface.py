# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The port a worker binds a delivery's correlation id onto its log lines through."""

from __future__ import annotations

from contextlib import AbstractContextManager
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.correlation_id import CorrelationId


@runtime_checkable
class LogCorrelationScopeInterface(Protocol):
    def bound(self, correlation_id: CorrelationId) -> AbstractContextManager[str]:
        """Binds `correlation_id` onto every log line inside the block."""
        ...
