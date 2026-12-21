# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contracts behind `vibey queue` (ADR-0054).

Mirrors `vibey/cli/queue.py` (ADR-0016). Interfaces declare; they never consume. The
types the seams are declared over are imported under TYPE_CHECKING only.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.contracts.queue_entry import QueueEntry
    from vibey.domain.engine.models.priority_change import PriorityChange


@runtime_checkable
class QueuePresenterInterface(Protocol):
    """Renders the queue and a change to it: for a person first, a program second."""

    def entries(self, entries: Sequence[QueueEntry]) -> list[str]:
        """One line per unfinished job, running work first, then claim order, with
        every bumped job marked by its place."""
        ...

    def entries_json(self, project_id: UUID, entries: Sequence[QueueEntry]) -> str: ...

    def change(self, change: PriorityChange) -> list[str]:
        """What moved and what was already ahead -- or, when nothing moved, why."""
        ...

    def change_json(self, change: PriorityChange) -> str: ...

    def reap(self, report: Any) -> list[str]:
        """What a reaper pass did, what is stuck, and what it could not read."""
        ...

    def reap_json(self, report: Any) -> str: ...
