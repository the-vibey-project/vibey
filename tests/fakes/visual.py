# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The VISUAL_DESIGN ports in memory: an inventory from a script, kept as it is saved."""

from __future__ import annotations

from collections.abc import Sequence
from uuid import UUID

from vibey.application.engine.models.design_event import DesignEvent
from vibey.domain.engine.services.visual_inventory import VisualInventory


class InMemoryVisualInventoryRepository:
    """Implements `VisualInventoryRepositoryInterface`."""

    def __init__(self, known_projects: set[UUID] | None = None) -> None:
        self._known = known_projects
        self.inventories: dict[tuple[UUID, int], VisualInventory] = {}
        self.published: list[tuple[UUID, int, VisualInventory]] = []

    async def save(self, project_id: UUID, cycle: int, inventory: VisualInventory) -> None:
        self._require(project_id)
        self.inventories[(project_id, cycle)] = inventory

    async def load(self, project_id: UUID, cycle: int) -> VisualInventory | None:
        self._require(project_id)
        return self.inventories.get((project_id, cycle))

    async def publish(self, project_id: UUID, cycle: int, inventory: VisualInventory) -> None:
        self._require(project_id)
        self.published.append((project_id, cycle, inventory))

    def _require(self, project_id: UUID) -> None:
        if self._known is not None and project_id not in self._known:
            raise LookupError(f"unknown project {project_id}")


class ScriptedInventoryProducer:
    """Implements `VisualInventoryProducerInterface` with one prepared inventory."""

    def __init__(self, result: VisualInventory) -> None:
        self._result = result
        self.inputs: list[tuple[DesignEvent, ...]] = []

    async def inventory(self, events: Sequence[DesignEvent]) -> VisualInventory:
        self.inputs.append(tuple(events))
        return self._result
