# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contracts behind the PostgreSQL side of changing a project's caps (`vibey budget`).

Mirrors `vibey/infrastructure/db/project_budget_store.py` (ADR-0016). Interfaces declare;
they never consume. The domain and draft types are imported under TYPE_CHECKING only.
"""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.project_record import ProjectRecord
    from vibey.domain.engine.services.interfaces.cap_change_interface import CapChangeInterface
    from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft


@runtime_checkable
class BudgetCapDraftBuilderInterface(Protocol):
    """Builds the `BudgetCapChanged` ledger draft for one changed cap."""

    def build(
        self,
        project: ProjectRecord,
        change: CapChangeInterface,
        *,
        by: str,
        account: str,
        at: datetime,
    ) -> LedgerEventDraft:
        """Filed under the project's cycle and phase, `trusted`, with no engine and no
        job. Raises `WrongPhase` for a phase this vibey does not know."""
        ...
