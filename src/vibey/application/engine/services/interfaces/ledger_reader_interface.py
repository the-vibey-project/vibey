# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.domain.engine.models.ledger_event import LedgerEvent


@runtime_checkable
class LedgerReaderInterface(Protocol):
    """Read access to the durable project ledger -- the wind-down
    orchestrator's source for the events the no-loss gate verifies."""

    async def all_for_project(self, project_id: UUID) -> tuple[LedgerEvent, ...]: ...
