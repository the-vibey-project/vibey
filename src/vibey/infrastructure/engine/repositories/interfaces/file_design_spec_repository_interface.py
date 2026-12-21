# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `FileDesignSpecRepository` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.domain.engine.services.interfaces.design_spec_interface import DesignSpecInterface


@runtime_checkable
class FileDesignSpecRepositoryInterface(Protocol):
    async def save(self, project_id: UUID, cycle: int, spec: DesignSpecInterface) -> None: ...

    async def load(self, project_id: UUID, cycle: int) -> DesignSpecInterface | None: ...

    async def publish(self, project_id: UUID, cycle: int, spec: DesignSpecInterface) -> None: ...
