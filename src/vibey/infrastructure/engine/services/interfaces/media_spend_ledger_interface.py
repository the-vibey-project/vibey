# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol
from uuid import UUID

if TYPE_CHECKING:
    from vibey.domain.engine.models.ledger_event import LedgerEvent
    from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft


class MediaSpendLedgerInterface(Protocol):
    """The slice of the ledger the spend recorder appends to and reads back."""

    async def append(self, draft: LedgerEventDraft) -> LedgerEvent: ...

    async def all_for_project(self, project_id: UUID) -> tuple[LedgerEvent, ...]: ...
