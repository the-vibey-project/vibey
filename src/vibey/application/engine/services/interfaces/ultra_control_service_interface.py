# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.contracts.ultra_status import UltraStatus


@runtime_checkable
class UltraControlServiceInterface(Protocol):
    """Starts and stops a project's ULTRA run and declares or withdraws no cap."""

    async def status(self, project_id: UUID) -> UltraStatus:
        """Raises `UnknownProject` for no such project."""
        ...

    async def start(self, project_id: UUID, *, by: str | None = ...) -> UltraStatus: ...

    async def stop(self, project_id: UUID, *, by: str | None = ...) -> UltraStatus:
        """Binds at the next pass boundary. One action, always available."""
        ...

    async def declare_no_cap(
        self, project_id: UUID, *, phrase: str, by: str | None = ...
    ) -> UltraStatus:
        """Raises `InvalidBudgetChange` unless `phrase` is the no-cap phrase exactly. The
        warnings are the caller's to show first; this records the declaration."""
        ...

    async def keep_cap(self, project_id: UUID, *, by: str | None = ...) -> UltraStatus:
        """Withdraws the declaration. One action, binding at the next pass."""
        ...
