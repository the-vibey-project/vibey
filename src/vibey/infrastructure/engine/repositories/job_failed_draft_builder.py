# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from datetime import datetime

from vibey.application.engine.contracts.job_record import JobRecord
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.services.correlation import Correlation
from vibey.domain.engine.services.failure_signature import FailureSignature
from vibey.domain.engine.services.interfaces.delivery_correlation_interface import (
    DeliveryCorrelationInterface,
)
from vibey.domain.engine.services.ledger import Ledger
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft
from vibey.infrastructure.engine.repositories.interfaces.job_failed_draft_builder_interface import (
    JobFailedDraftBuilderInterface,
)


class JobFailedDraftBuilder(JobFailedDraftBuilderInterface):
    """Turns one failed run into its `JobFailed` ledger draft. Stateless."""

    def __init__(
        self, correlation: DeliveryCorrelationInterface = Correlation.delivery_correlation()
    ) -> None:
        self._correlation = correlation

    def draft(
        self,
        job: JobRecord,
        signature: FailureSignature,
        *,
        detail: str,
        phase: Phase,
        at: datetime,
    ) -> LedgerEventDraft:
        from vibey.infrastructure.engine.repositories.job_failure_history_support import (
            JobFailureHistorySupport,
        )

        payload: dict[str, object] = {
            "job_id": str(job.id),
            "job_kind": job.kind,
            "work_item_id": job.work_item_id,
            "attempt": job.attempts,
            "max_attempts": job.max_attempts,
            **signature.payload(),
            "detail": detail[: JobFailureHistorySupport.DETAIL_LIMIT],
        }
        return LedgerEventDraft(
            project_id=job.project_id,
            cycle=job.cycle,
            phase=phase,
            kind=EventKind.JOB_FAILED,
            engine_id=None,
            job_id=job.id,
            causation_id=None,
            correlation_id=self._correlation.for_project(job.project_id).value,
            provenance=Provenance.TRUSTED,
            produced_at=at,
            payload=payload,
            digest=Ledger.digest_event(payload),
        )
