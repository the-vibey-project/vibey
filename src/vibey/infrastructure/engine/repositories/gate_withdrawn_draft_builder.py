# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.application.engine.contracts.human_gate_record import HumanGateRecord
from vibey.application.engine.contracts.project_record import ProjectRecord
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.services.abandonment import Abandonment
from vibey.domain.engine.services.correlation import Correlation
from vibey.domain.engine.services.interfaces.abandonment_policy_interface import (
    AbandonmentPolicyInterface,
)
from vibey.domain.engine.services.interfaces.delivery_correlation_interface import (
    DeliveryCorrelationInterface,
)
from vibey.domain.engine.services.ledger import Ledger
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft
from vibey.infrastructure.engine.repositories.interfaces.gate_withdrawn_draft_builder_interface import (
    GateWithdrawnDraftBuilderInterface,
)


class GateWithdrawnDraftBuilder(GateWithdrawnDraftBuilderInterface):
    """Turns one gate an abandonment closed into its `GateWithdrawn` ledger draft.

    Filed under abandoned -- the phase the same transaction moved the project into --
    and its cycle, with no engine and no job of its own (the gate's job is in the
    payload), at the transaction's own time. `trusted`: a person abandoned the project
    through vibey's own command; `by` is the label they chose and `account` the
    operating system's name for who ran it.
    """

    def __init__(
        self,
        policy: AbandonmentPolicyInterface = Abandonment.abandonment_policy(),
        correlation: DeliveryCorrelationInterface = Correlation.delivery_correlation(),
    ) -> None:
        self._policy = policy
        self._correlation = correlation

    def build(
        self, settled: ProjectRecord, gate: HumanGateRecord, *, by: str, account: str
    ) -> LedgerEventDraft:
        payload = self._policy.withdrawal_payload(
            gate_id=gate.gate_id,
            gate_kind=gate.kind,
            job_id=gate.job_id,
            request_id=self._policy.request_id(settled.project_id),
            by=by,
            account=account,
        )
        return LedgerEventDraft(
            project_id=settled.project_id,
            cycle=settled.cycle,
            phase=Phase.ABANDONED,
            kind=EventKind.GATE_WITHDRAWN,
            engine_id=None,
            job_id=None,
            causation_id=None,
            correlation_id=self._correlation.for_project(settled.project_id).value,
            provenance=Provenance.TRUSTED,
            produced_at=settled.updated_at,
            payload=payload,
            digest=Ledger.digest_event(payload),
        )
