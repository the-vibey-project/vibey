# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from datetime import datetime
from uuid import UUID

from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.services.correlation import Correlation
from vibey.domain.engine.services.interfaces.delivery_correlation_interface import (
    DeliveryCorrelationInterface,
)
from vibey.domain.engine.services.ledger import Ledger
from vibey.domain.engine.services.reap_verdict import ReapVerdict
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft
from vibey.infrastructure.engine.repositories.interfaces.reap_event_draft_builder_interface import (
    ReapEventDraftBuilderInterface,
)


class ReapEventDraftBuilder(ReapEventDraftBuilderInterface):
    """Turns a verdict into its `QueueReaped` ledger draft.

    A lease or ready-work verdict is vibey's own measurement and is `trusted`. A dead
    letter's verdict carries the queue and reason its message's headers claimed, which a
    publisher can write, so it is `untrusted`: data to record, never instruction (SD-01 §4).
    """

    def __init__(
        self, correlation: DeliveryCorrelationInterface = Correlation.delivery_correlation()
    ) -> None:
        self._correlation = correlation

    def draft(
        self,
        verdict: ReapVerdict,
        *,
        project_id: UUID,
        cycle: int,
        phase: Phase,
        job_id: UUID | None,
        at: datetime,
        provenance: Provenance = Provenance.TRUSTED,
    ) -> LedgerEventDraft:
        payload = verdict.payload()
        return LedgerEventDraft(
            project_id=project_id,
            cycle=cycle,
            phase=phase,
            kind=EventKind.QUEUE_REAPED,
            engine_id=None,
            job_id=job_id,
            causation_id=None,
            correlation_id=self._correlation.for_project(project_id).value,
            provenance=provenance,
            produced_at=at,
            payload=payload,
            digest=Ledger.digest_event(payload),
        )
