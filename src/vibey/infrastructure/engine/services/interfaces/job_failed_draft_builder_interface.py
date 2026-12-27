# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contracts behind a job's failures on the ledger.

Mirrors `vibey/infrastructure/db/job_failure_history.py` (ADR-0016). Interfaces declare;
they never consume. The DTO, domain and draft types are imported under TYPE_CHECKING only.
"""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.job_record import JobRecord
    from vibey.domain.engine.models.phase import Phase
    from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft


@runtime_checkable
class JobFailedDraftBuilderInterface(Protocol):
    """Builds the `JobFailed` draft for one failed run of a job's handler."""

    def draft(
        self, job: JobRecord, signature: Any, *, detail: str, phase: Phase, at: datetime
    ) -> LedgerEventDraft: ...
