# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The optional visual-design interstitial."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol, runtime_checkable
from uuid import UUID

from vibey.application.engine.design import (
    DesignEvent,
)
from vibey.domain.engine.visual import VisualInventory


@runtime_checkable
class VisualInventoryProducer(Protocol):
    async def inventory(self, events: Sequence[DesignEvent]) -> VisualInventory: ...


@runtime_checkable
class VisualInventoryRepository(Protocol):
    async def save(self, project_id: UUID, cycle: int, inventory: VisualInventory) -> None: ...

    async def load(self, project_id: UUID, cycle: int) -> VisualInventory | None: ...

    async def publish(self, project_id: UUID, cycle: int, inventory: VisualInventory) -> None: ...
