# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `GateNoticeDraftBuilder` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.phase import Phase
    from vibey.domain.engine.services.interfaces.gate_notice_interface import GateNoticeInterface
    from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft


@runtime_checkable
class GateNoticeDraftBuilderInterface(Protocol):
    def draft(
        self, notice: GateNoticeInterface, *, cycle: int, phase: Phase, at: datetime
    ) -> LedgerEventDraft: ...
