# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from datetime import datetime
from uuid import UUID

from vibey.application.engine.contracts.project_record import ProjectRecord
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.models.wrong_phase import WrongPhase
from vibey.domain.engine.services.correlation import Correlation
from vibey.domain.engine.services.interfaces.cap_change_interface import CapChangeInterface
from vibey.domain.engine.services.interfaces.delivery_correlation_interface import (
    DeliveryCorrelationInterface,
)
from vibey.domain.engine.services.ledger import Ledger
from vibey.domain.engine.services.phase_support import StoredPhase
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft
from vibey.infrastructure.engine.repositories.interfaces.budget_cap_draft_builder_interface import (
    BudgetCapDraftBuilderInterface,
)


class BudgetCapDraftBuilder(BudgetCapDraftBuilderInterface):
    """Turns one changed cap into its `BudgetCapChanged` ledger draft.

    Filed under the project's cycle and phase as its locked row holds them, with no
    engine and no job: a person changed the cap, through vibey's own command. `trusted`
    for that reason -- the `by` it carries is a label the caller chose, and `account`,
    the operating system's name for who ran the command, is recorded beside it.
    """

    def __init__(
        self, correlation: DeliveryCorrelationInterface = Correlation.delivery_correlation()
    ) -> None:
        self._correlation = correlation

    def build(
        self,
        project: ProjectRecord,
        change: CapChangeInterface,
        *,
        by: str,
        account: str,
        at: datetime,
    ) -> LedgerEventDraft:
        phase = self._recordable(project.project_id, project.phase)
        payload = change.payload(by=by, account=account)
        return LedgerEventDraft(
            project_id=project.project_id,
            cycle=project.cycle,
            phase=phase,
            kind=EventKind.BUDGET_CAP_CHANGED,
            engine_id=None,
            job_id=None,
            causation_id=None,
            correlation_id=self._correlation.for_project(project.project_id).value,
            provenance=Provenance.TRUSTED,
            produced_at=at,
            payload=payload,
            digest=Ledger.digest_event(payload),
        )

    @staticmethod
    def _recordable(project_id: UUID, phase: StoredPhase) -> Phase:
        """The phase to file a change under. Writers stay strict (vibey#287): nothing
        is recorded under a phase this vibey cannot vouch for, so the change is refused
        and the transaction that wrote the config rolls back with it."""
        if not isinstance(phase, Phase):
            raise WrongPhase(
                f"project {project_id} is in phase {phase.value!r}, which this vibey does "
                "not know; it will not record a budget change there"
            )
        return phase
