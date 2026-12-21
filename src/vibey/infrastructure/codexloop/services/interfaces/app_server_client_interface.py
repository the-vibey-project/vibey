# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `AppServerClient` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.codexloop.models.plan_windows import PlanWindows


@runtime_checkable
class AppServerClientInterface(Protocol):
    async def read_rate_limits(self) -> PlanWindows | None:
        """Return plan windows, or ``None`` on any failure. Never raises."""
        ...
