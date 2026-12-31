# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.work_item import WorkItem
from vibey.domain.engine.services.interfaces.planned_item_interface import PlannedItemInterface


@runtime_checkable
class DecompositionPlannerInterface(Protocol):
    """Judges a decomposition whole, then orders it -- never one item at a time,
    because a plan read item by item is only found wrong after part of it has
    been acted on."""

    def violations(
        self,
        items: Sequence[PlannedItemInterface],
        *,
        criteria_ids: Sequence[str],
        walking_skeleton_item_id: str,
    ) -> tuple[str, ...]:
        """Every rule the plan breaks, each named; empty means it can enter BUILD."""
        ...

    def in_dependency_order[ItemT: PlannedItemInterface](
        self, items: Sequence[Any]
    ) -> tuple[Any, ...]:
        """The same items, every dependency before its dependents, otherwise in
        the order given. Defined only for a plan `violations` accepts."""
        ...

    def serialized(
        self, items: Sequence[WorkItem], *, walking_skeleton_item_id: str
    ) -> tuple[WorkItem, ...]:
        """A dependency-ordered plan, with items that would conflict at merge made sequential."""
        ...
