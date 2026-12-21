# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contracts behind the PostgreSQL side of queue reaping (ADR-0056).

Mirrors `vibey/infrastructure/db/queue_reap_store.py` (ADR-0016). Interfaces declare; they
never consume. The domain and draft types are imported under TYPE_CHECKING only.
"""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.domain.engine.models.phase import Phase
    from vibey.domain.engine.models.provenance import Provenance
    from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft


@runtime_checkable
class ReapEventDraftBuilderInterface(Protocol):
    """Builds the `QueueReaped` ledger draft for one verdict."""

    def draft(
        self,
        verdict: Any,
        *,
        project_id: UUID,
        cycle: int,
        phase: Phase,
        job_id: UUID | None,
        at: datetime,
        provenance: Provenance = ...,
    ) -> LedgerEventDraft:
        """The object, condition, measured value, threshold and action, as the payload."""
        ...
