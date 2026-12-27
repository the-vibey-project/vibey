# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from datetime import datetime
from uuid import UUID

from vibey.application.engine.contracts.human_gate_record import HumanGateRecord
from vibey.application.engine.contracts.project_record import ProjectRecord
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.models.wrong_phase import WrongPhase
from vibey.domain.engine.services.correlation import Correlation
from vibey.domain.engine.services.interfaces.delivery_correlation_interface import (
    DeliveryCorrelationInterface,
)
from vibey.domain.engine.services.ledger import Ledger
from vibey.domain.engine.services.phase_support import StoredPhase
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft
from vibey.infrastructure.engine.repositories.interfaces.gate_answered_draft_builder_interface import (
    GateAnsweredDraftBuilderInterface,
)


class GateAnsweredDraftBuilder(GateAnsweredDraftBuilderInterface):
    """Turns one answered gate into its `GateAnswered` ledger draft.

    Filed under the project's cycle and phase as they stand when the answer lands, with
    no engine and no job of its own (the gate's job is in the payload): a person
    answered, through vibey's own command or a client of it. `trusted` for that reason --
    `by` is a label the caller chose, and `account`, the operating system's name for who
    ran the command, is recorded beside it.
    """

    def __init__(
        self, correlation: DeliveryCorrelationInterface = Correlation.delivery_correlation()
    ) -> None:
        self._correlation = correlation

    def build(
        self,
        project: ProjectRecord,
        gate: HumanGateRecord,
        *,
        account: str | None,
        at: datetime,
    ) -> LedgerEventDraft:
        phase = self._recordable(project.project_id, project.phase)
        payload: dict[str, object] = {
            "gate_id": str(gate.gate_id),
            "gate_kind": gate.kind,
            "job_id": str(gate.job_id) if gate.job_id is not None else None,
            "request_id": gate.answer_request_id,
            "by": gate.answered_by,
            "account": account,
            "answer": dict(gate.answer or {}),
        }
        return LedgerEventDraft(
            project_id=gate.project_id,
            cycle=project.cycle,
            phase=phase,
            kind=EventKind.GATE_ANSWERED,
            engine_id=None,
            job_id=None,
            causation_id=None,
            correlation_id=self._correlation.for_project(gate.project_id).value,
            provenance=Provenance.TRUSTED,
            produced_at=at,
            payload=payload,
            digest=Ledger.digest_event(payload),
        )

    @staticmethod
    def _recordable(project_id: UUID, phase: StoredPhase) -> Phase:
        """The phase to file an answer under. Writers stay strict (vibey#287): nothing is
        recorded under a phase this vibey cannot vouch for, so the answer is refused and
        the transaction that wrote it rolls back with it."""
        if not isinstance(phase, Phase):
            raise WrongPhase(
                f"project {project_id} is in phase {phase.value!r}, which this vibey does "
                "not know; it will not record an answer there"
            )
        return phase
