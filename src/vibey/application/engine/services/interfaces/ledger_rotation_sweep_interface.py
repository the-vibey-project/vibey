# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `LedgerRotationSweep` offers; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.domain.engine.models.ledger_window import LedgerWindow


@runtime_checkable
class LedgerRotationSweepInterface(Protocol):
    async def run(self, project_id: UUID | None = ...) -> tuple[LedgerWindow, ...]:
        """One sweep over one project, or every project."""
        ...

    async def run_if_due(self, project_id: UUID | None) -> tuple[LedgerWindow, ...] | None:
        """A sweep at most once per interval per scope and process; None when not due."""
        ...
