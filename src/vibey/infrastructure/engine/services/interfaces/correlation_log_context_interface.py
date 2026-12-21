# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract for binding a delivery's correlation id into the log context.

An interface module imports the standard library and other interfaces, and
nothing else from its own tree (ADR-0016) -- hence the domain interface below
rather than the concrete ``CorrelationId``.
"""

from __future__ import annotations

from contextlib import AbstractContextManager
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.correlation_id import CorrelationId


@runtime_checkable
class CorrelationLogContextInterface(Protocol):
    """Puts the delivery's correlation id on every log line in its scope."""

    @property
    def field(self) -> str:
        """The key the id is rendered under."""
        ...

    def bind(self, correlation_id: CorrelationId) -> None:
        """Bind the id for this context, until ``clear`` or process exit."""
        ...

    def clear(self) -> None:
        """Unbind the id. Safe when nothing is bound."""
        ...

    def bound(self, correlation_id: CorrelationId) -> AbstractContextManager[str]:
        """Bind for a ``with`` block, restoring the prior binding on exit."""
        ...
