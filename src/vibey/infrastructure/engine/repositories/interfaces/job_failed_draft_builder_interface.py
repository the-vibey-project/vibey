# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `JobFailedDraftBuilder` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.job_record import JobRecord
    from vibey.domain.engine.models.phase import Phase
    from vibey.domain.engine.services.interfaces.failure_signature_interface import (
        FailureSignatureInterface,
    )
    from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft


@runtime_checkable
class JobFailedDraftBuilderInterface(Protocol):
    def draft(
        self,
        job: JobRecord,
        signature: FailureSignatureInterface,
        *,
        detail: str,
        phase: Phase,
        at: datetime,
    ) -> LedgerEventDraft: ...
