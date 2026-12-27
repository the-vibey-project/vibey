# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `BudgetCapDraftBuilder` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.project_record import ProjectRecord
    from vibey.domain.engine.services.interfaces.cap_change_interface import CapChangeInterface
    from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft


@runtime_checkable
class BudgetCapDraftBuilderInterface(Protocol):
    def build(
        self,
        project: ProjectRecord,
        change: CapChangeInterface,
        *,
        by: str,
        account: str,
        at: datetime,
    ) -> LedgerEventDraft: ...
