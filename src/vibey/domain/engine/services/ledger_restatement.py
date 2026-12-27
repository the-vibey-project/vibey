# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping, Sequence
from uuid import UUID

from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.ledger_identity import LedgerIdentity
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.services.interfaces.ledger_restatement_interface import (
    LedgerRestatementInterface,
)


class LedgerRestatement(LedgerRestatementInterface):
    """A redelivered job records its own claims once (vibey#1887).

    An append is a restatement only when the ledger's latest word on the same identity is
    this job's, of the same kind, cycle and phase, with a byte-identical payload. Anything
    else is appended: a changed measurement, a claim the finding's state has moved on from,
    another job's word since, an engine run's event (``causation_id``), an entry with no job,
    and every kind that carries no identity. The ledger stays append-only: nothing already
    written is touched, and a suppressed append would have added no information.
    """

    _FAMILIES: tuple[tuple[str, frozenset[EventKind]], ...] = (
        ("artifact_id", frozenset({EventKind.ARTIFACT_PRODUCED})),
        ("assumption_id", frozenset({EventKind.ASSUMPTION_STATED})),
        ("decision_id", frozenset({EventKind.DECISION_RECORDED})),
        ("finding_id", frozenset({EventKind.FINDING_RAISED, EventKind.FINDING_RESOLVED})),
        ("question_id", frozenset({EventKind.QUESTION_ASKED, EventKind.ANSWER_GIVEN})),
    )

    def identity(
        self,
        kind: EventKind,
        payload: Mapping[str, object],
        *,
        job_id: UUID | None,
        causation_id: UUID | None,
    ) -> LedgerIdentity | None:
        if job_id is None or causation_id is not None:
            return None
        for field, kinds in self._FAMILIES:
            value = payload.get(field)
            if kind in kinds and isinstance(value, str):
                return LedgerIdentity(field=field, value=value, kinds=kinds)
        return None

    def latest(self, events: Sequence[LedgerEvent], identity: LedgerIdentity) -> LedgerEvent | None:
        about = [
            event
            for event in events
            if event.kind in identity.kinds and event.payload.get(identity.field) == identity.value
        ]
        return max(about, key=lambda event: event.seq, default=None)

    def restates(
        self,
        latest: LedgerEvent | None,
        *,
        job_id: UUID | None,
        cycle: int,
        phase: Phase,
        kind: EventKind,
        digest: str,
    ) -> bool:
        return latest is not None and (
            latest.job_id,
            latest.cycle,
            latest.phase,
            latest.kind,
            latest.digest,
        ) == (job_id, cycle, phase, kind, digest)
