# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contracts behind gate notices on the ledger.

Mirrors `vibey/infrastructure/db/gate_notice_store.py` (ADR-0016). Interfaces declare; they
never consume. The domain and draft types are imported under TYPE_CHECKING only.
"""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.phase import Phase
    from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft


@runtime_checkable
class GateNoticeDraftBuilderInterface(Protocol):
    """Builds the `GateNotified` or `GateNoticeUndeliverable` draft for one notice."""

    def draft(self, notice: Any, *, cycle: int, phase: Phase, at: datetime) -> LedgerEventDraft: ...
