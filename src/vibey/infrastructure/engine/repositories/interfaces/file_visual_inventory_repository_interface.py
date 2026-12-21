# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `FileVisualInventoryRepository` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.domain.engine.services.interfaces.visual_inventory_interface import (
        VisualInventoryInterface,
    )


@runtime_checkable
class FileVisualInventoryRepositoryInterface(Protocol):
    async def save(
        self, project_id: UUID, cycle: int, inventory: VisualInventoryInterface
    ) -> None: ...

    async def load(self, project_id: UUID, cycle: int) -> VisualInventoryInterface | None: ...

    async def publish(
        self, project_id: UUID, cycle: int, inventory: VisualInventoryInterface
    ) -> None: ...
