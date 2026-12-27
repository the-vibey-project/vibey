# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ConnectionEventAppender` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.ledger_event import LedgerEvent
    from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft


@runtime_checkable
class ConnectionEventAppenderInterface(Protocol):
    async def append(self, conn: Any, draft: LedgerEventDraft) -> LedgerEvent: ...
