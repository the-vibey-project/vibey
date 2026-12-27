# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.domain.engine.models.correlation_id import CorrelationId


@runtime_checkable
class DeliveryCorrelationInterface(Protocol):
    """Derives delivery correlation ids. Deterministic: same project, same id."""

    @property
    def namespace(self) -> UUID:
        """The namespace every id from this deriver is folded into."""
        ...

    def for_project(self, project_id: UUID) -> CorrelationId:
        """The delivery's correlation id. Never keyed on the cycle."""
        ...
