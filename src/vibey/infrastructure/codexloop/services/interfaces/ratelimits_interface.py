# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Ratelimits` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.codexloop.models.plan_windows import PlanWindows


@runtime_checkable
class RatelimitsInterface(Protocol):
    @staticmethod
    def plan_windows_from_rpc(result: object, *, now: datetime) -> PlanWindows | None:
        """Return ``PlanWindows`` from an RPC ``result`` payload, or ``None``."""
        ...
