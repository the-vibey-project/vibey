# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.domain.engine.models.ledger_event import LedgerEvent


@runtime_checkable
class LedgerRangeReaderInterface(Protocol):
    """Reads one project's ledger by position: every event with `from_seq <= seq <=
    to_seq`, in seq order. The hub's live feed resumes through it (sub-doctrine 10.g)."""

    async def range(
        self, project_id: UUID, *, from_seq: int, to_seq: int
    ) -> tuple[LedgerEvent, ...]: ...
