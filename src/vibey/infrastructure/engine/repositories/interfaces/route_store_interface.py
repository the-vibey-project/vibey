# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The route store seam. Interfaces declare; they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from datetime import datetime
    from uuid import UUID

    from vibey.domain.engine.models.run_routed import RunRouted


@runtime_checkable
class RouteStoreInterface(Protocol):
    """A loop's routes, each stored once (ADR-0046 §3)."""

    def create_once(self, routed: RunRouted) -> RunRouted:
        """Store `routed` unless its route id already has a route; return the stored one."""
        ...

    def get(self, route_id: UUID) -> RunRouted | None:
        """The stored route, or None when there is no readable one."""
        ...

    def prune(self, older_than: datetime) -> int:
        """Delete routes made before `older_than`; return how many."""
        ...
