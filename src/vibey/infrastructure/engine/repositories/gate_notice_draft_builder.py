# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from datetime import datetime

from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.services.correlation import Correlation
from vibey.domain.engine.services.gate_notice import GateNotice
from vibey.domain.engine.services.interfaces.delivery_correlation_interface import (
    DeliveryCorrelationInterface,
)
from vibey.domain.engine.services.ledger import Ledger
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft
from vibey.infrastructure.engine.repositories.interfaces.gate_notice_draft_builder_interface import (
    GateNoticeDraftBuilderInterface,
)


class GateNoticeDraftBuilder(GateNoticeDraftBuilderInterface):
    """Turns one notice into its ledger draft. Stateless."""

    def __init__(
        self, correlation: DeliveryCorrelationInterface = Correlation.delivery_correlation()
    ) -> None:
        self._correlation = correlation

    def draft(
        self, notice: GateNotice, *, cycle: int, phase: Phase, at: datetime
    ) -> LedgerEventDraft:
        payload = notice.payload()
        return LedgerEventDraft(
            project_id=notice.project_id,
            cycle=cycle,
            phase=phase,
            kind=notice.event_kind,
            engine_id=None,
            job_id=None,
            causation_id=None,
            correlation_id=self._correlation.for_project(notice.project_id).value,
            provenance=Provenance.TRUSTED,
            produced_at=at,
            payload=payload,
            digest=Ledger.digest_event(payload),
        )
