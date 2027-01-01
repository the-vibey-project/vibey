# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `EnginePlan` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.work_item import WorkItem
    from vibey.domain.engine.services.interfaces.decomposition_planner_interface import (
        DecompositionPlannerInterface,
    )


@runtime_checkable
class EnginePlanInterface(Protocol):
    @staticmethod
    def fold_verification_only(items: Sequence[WorkItem]) -> tuple[WorkItem, ...]:
        """Absorbs every item that builds nothing into the item it verifies."""
        ...

    @classmethod
    def decomposition_planner(cls) -> DecompositionPlannerInterface: ...

    @staticmethod
    def validate_decomposition(
        items: Sequence[WorkItem], *, criteria_ids: Sequence[str], walking_skeleton_item_id: str
    ) -> tuple[str, ...]:
        """Returns violations; empty means the decomposition can enter BUILD."""
        ...

    @staticmethod
    def build_parallelism(
        *, asked: int, engines: int | None, config_parallelism: int | None, cpu_count: int
    ) -> tuple[int, str]:
        """The lanes a worker runs, and what cut them below `asked` (empty when nothing did)."""
        ...

    @staticmethod
    def declared_parallelism(config: Mapping[str, object]) -> int | None:
        """`[phases.build] parallelism` from a project's config, or None when unset."""
        ...
