# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.domain.engine.models.bump_plan import BumpPlan
    from vibey.domain.engine.models.queued_job import QueuedJob


@runtime_checkable
class BumpPlannerInterface(Protocol):
    """Decides what a bump moves: the target and every unfinished dependency."""

    def plan(
        self, target: UUID, jobs: Mapping[UUID, QueuedJob], *, finished_ok: bool = ...
    ) -> BumpPlan:
        """`jobs` holds the target and its unfinished dependencies, transitively, with
        the finished ones they name. Raises `NotReorderable` for a finished or unknown
        target (unless `finished_ok`, which makes a finished target a no-op),
        `DependencyCannotFinish` for a failed, cancelled or unknown dependency,
        `DependencyCycle` for a ring, and `LookupError` for a job the snapshot lacks."""
        ...
