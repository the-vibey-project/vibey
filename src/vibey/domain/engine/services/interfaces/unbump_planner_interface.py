# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.domain.engine.models.queued_job import QueuedJob
    from vibey.domain.engine.models.unbump_plan import UnbumpPlan


@runtime_checkable
class UnbumpPlannerInterface(Protocol):
    """Decides what an un-bump clears: the target, and whatever the lane no longer
    derives once the target leaves the named set."""

    def plan(self, target: UUID, jobs: Mapping[UUID, QueuedJob]) -> UnbumpPlan:
        """`jobs` holds the target and every unfinished job of its project. Raises
        `NotReorderable` for a finished or unknown target, `DependentsStillBumped` while
        another named job depends on it, and `LookupError` for a target the snapshot
        lacks."""
        ...
