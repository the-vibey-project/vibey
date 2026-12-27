# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping

from vibey.application.engine.contracts.project_record import ProjectRecord
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.services.correlation import Correlation
from vibey.domain.engine.services.interfaces.delivery_correlation_interface import (
    DeliveryCorrelationInterface,
)
from vibey.domain.engine.services.ledger import Ledger
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft
from vibey.infrastructure.engine.repositories.interfaces.phase_transitioned_draft_builder_interface import (
    PhaseTransitionedDraftBuilderInterface,
)


class PhaseTransitionedDraftBuilder(PhaseTransitionedDraftBuilderInterface):
    """Turns a settled phase move into the `PhaseTransitioned` draft.

    The event is filed under the phase the project is now IN, with the cycle
    and `produced_at` the same UPDATE returned, so the row and the event are
    one consistent snapshot of the transaction that made both. The payload
    fields are the four handoff-protocol.md names for this kind.

    `produced_at` is database time, deliberately and not by omission. The
    alternative is the caller's Clock, which every other ledger writer uses,
    and it was rejected here: this event's whole claim is that it and the
    project row were written by one statement, and a clock reading taken
    outside the transaction would put the event's `produced_at` at odds with
    the `updated_at` the very same UPDATE wrote into the row it describes.
    The cost is real and is stated rather than hidden: the ledger now carries
    two time sources -- handler clocks for everything else, the database for
    this kind -- and nothing checks their skew. A caller that needs the two
    reconciled must reconcile them, and `transition` returns the settled
    record precisely so it can (see
    tests/infrastructure/db/test_design_interview_end_to_end.py, which pins
    this event's `produced_at` to that record instead of to its FixedClock).
    """

    def __init__(
        self, correlation: DeliveryCorrelationInterface = Correlation.delivery_correlation()
    ) -> None:
        self._correlation = correlation

    def build(
        self,
        settled: ProjectRecord,
        expected: Phase,
        guard: str | None,
        *,
        attribution: Mapping[str, object] | None = None,
    ) -> LedgerEventDraft:
        """Build the draft for one settled transition.

        `guard` is carried end to end -- port, interface and payload -- but no
        application call site passes one today, so every event this writes in
        production records `guard: null`. That is disclosed rather than tidied
        away, because on an append-only ledger the two readings of a null are
        not the same claim: "this move was made with no guard in force" and
        "guards are not wired up yet" are different facts, and only the second
        is true. The parameter stays because removing it would make the seam
        less configurable than it is (ADR-0018) and because the guard is the
        caller's to name, not this builder's to invent; what is missing is the
        call sites, and that is the work, not the signature. The one exception is
        an operator's abandonment (`vibey abandon`), which names its guard.

        `attribution` is what a person-made move adds beside the four fields --
        who made it, why, and what it stopped -- and is merged in after them, so
        it can add a field but never change one of the four.
        """
        phase = settled.phase
        if not isinstance(phase, Phase):
            # The CAS only ever sets a phase its caller named, so this is a row that
            # changed under it. Writers stay strict (vibey#287): never ledger a
            # phase this vibey cannot vouch for.
            raise ValueError(
                f"project {settled.project_id} settled in phase {phase.value!r}, which "
                "this vibey does not know; it will not ledger a move into it"
            )
        payload: dict[str, object] = dict(attribution or {})
        payload.update(
            {"from": expected.value, "to": phase.value, "cycle": settled.cycle, "guard": guard}
        )
        return LedgerEventDraft(
            project_id=settled.project_id,
            cycle=settled.cycle,
            phase=phase,
            kind=EventKind.PHASE_TRANSITIONED,
            engine_id=None,
            job_id=None,
            causation_id=None,
            correlation_id=self._correlation.for_project(settled.project_id).value,
            provenance=Provenance.TRUSTED,
            produced_at=settled.updated_at,
            payload=payload,
            digest=Ledger.digest_event(payload),
        )
