# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    pass


@runtime_checkable
class VisualInventoryRepositoryInterface(Protocol):
    async def save(self, project_id: UUID, cycle: int, inventory: Any) -> None: ...

    async def load(self, project_id: UUID, cycle: int) -> Any | None: ...

    async def publish(self, project_id: UUID, cycle: int, inventory: Any) -> None: ...
