# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `EnginePlan` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Sequence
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
        *, config_parallelism: int | None, eligible_items: int, cpu_count: int
    ) -> int:
        """Return the concurrency bound for BUILD: ``min(config, eligible×2, cpu)``."""
        ...
