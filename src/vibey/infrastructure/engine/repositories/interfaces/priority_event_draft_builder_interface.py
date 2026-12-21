# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `PriorityEventDraftBuilder` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.priority_change import PriorityChange
    from vibey.domain.engine.models.priority_context import PriorityContext
    from vibey.domain.engine.models.priority_refusal import PriorityRefusal
    from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft


@runtime_checkable
class PriorityEventDraftBuilderInterface(Protocol):
    def changed(
        self, change: PriorityChange, *, context: PriorityContext, at: datetime
    ) -> LedgerEventDraft: ...

    def refused(self, refusal: PriorityRefusal, *, at: datetime) -> LedgerEventDraft: ...
