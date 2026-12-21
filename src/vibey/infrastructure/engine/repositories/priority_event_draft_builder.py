# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from datetime import datetime
from uuid import UUID

from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.priority_action import PriorityAction
from vibey.domain.engine.models.priority_change import PriorityChange
from vibey.domain.engine.models.priority_context import PriorityContext
from vibey.domain.engine.models.priority_refusal import PriorityRefusal
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.services.correlation import Correlation
from vibey.domain.engine.services.interfaces.delivery_correlation_interface import (
    DeliveryCorrelationInterface,
)
from vibey.domain.engine.services.ledger import Ledger
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft
from vibey.infrastructure.engine.repositories.interfaces.priority_event_draft_builder_interface import (
    PriorityEventDraftBuilderInterface,
)


class PriorityEventDraftBuilder(PriorityEventDraftBuilderInterface):
    """Turns a reorder request's outcome into its ledger draft.

    Every request is filed under the project's current cycle and phase, with who asked
    in the payload (`by`) and the job it named as the event's `job_id`. `engine_id` is
    None because no engine acted. An admitted request is `trusted`; a refused one is
    `untrusted`, because what it carried came from outside the grant and is data to
    record, never instruction to follow (12.j, SD-01 §4).
    """

    def __init__(
        self, correlation: DeliveryCorrelationInterface = Correlation.delivery_correlation()
    ) -> None:
        self._correlation = correlation

    def changed(
        self, change: PriorityChange, *, context: PriorityContext, at: datetime
    ) -> LedgerEventDraft:
        kind = (
            EventKind.JOB_PRIORITY_UNBUMPED
            if change.action is PriorityAction.UNBUMP
            else EventKind.JOB_PRIORITY_BUMPED
        )
        payload: dict[str, object] = {
            "action": change.action.value,
            "by": change.requested_by,
            "target": str(change.target),
            "moved": [
                {"job_id": str(m.job_id), "bump_seq": m.bump_seq, "previous": m.previous}
                for m in change.moved
            ],
            "kept": [str(job_id) for job_id in change.kept],
            "named": change.named,
            "note": change.note,
        }
        # Exactly the jobs this request took out of the lane (ADR-0054 item 6): for an
        # un-bump, the target and what its leaving released; for any request, lane members
        # the lane no longer derived (a named job cancelled or failed with its
        # dependencies unfinished). `skipped` names those left because this vibey
        # cannot write them.
        cleared = change.moved if change.action is PriorityAction.UNBUMP else ()
        payload["removed"] = [str(m.job_id) for m in (*cleared, *change.swept)]
        payload["skipped"] = [str(job_id) for job_id in change.skipped]
        return self._draft(context, kind, change.target, Provenance.TRUSTED, at, payload)

    def refused(self, refusal: PriorityRefusal, *, at: datetime) -> LedgerEventDraft:
        payload: dict[str, object] = {
            "action": refusal.action.value,
            "by": refusal.context.requested_by,
            "target": str(refusal.job_id) if refusal.job_id is not None else None,
            "reason": refusal.reason,
        }
        return self._draft(
            refusal.context,
            EventKind.JOB_PRIORITY_REFUSED,
            refusal.job_id,
            Provenance.UNTRUSTED,
            at,
            payload,
        )

    def _draft(
        self,
        context: PriorityContext,
        kind: EventKind,
        job_id: UUID | None,
        provenance: Provenance,
        at: datetime,
        payload: dict[str, object],
    ) -> LedgerEventDraft:
        return LedgerEventDraft(
            project_id=context.project_id,
            cycle=context.cycle,
            phase=context.phase,
            kind=kind,
            engine_id=None,
            job_id=job_id,
            causation_id=None,
            correlation_id=self._correlation.for_project(context.project_id).value,
            provenance=provenance,
            produced_at=at,
            payload=payload,
            digest=Ledger.digest_event(payload),
        )
