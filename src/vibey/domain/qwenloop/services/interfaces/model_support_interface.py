# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ModelSupport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.qwenloop.models.capacity_kind import CapacityKind
    from vibey.domain.qwenloop.models.run_status import RunStatus


@runtime_checkable
class ModelSupportInterface(Protocol):
    @staticmethod
    def terminal_status(capacity: CapacityKind, completion_claimed: bool) -> RunStatus:
        """Capacity rejection always outranks a completion claim."""
        ...
