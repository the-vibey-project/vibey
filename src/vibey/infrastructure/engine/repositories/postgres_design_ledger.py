# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Adapter between DESIGN application events and the durable event ledger."""

from uuid import UUID

from vibey.application.engine.models.design_event import DesignEvent
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.services.correlation import Correlation
from vibey.domain.engine.services.interfaces.delivery_correlation_interface import (
    DeliveryCorrelationInterface,
)
from vibey.domain.engine.services.interfaces.shadow_evidence_interface import (
    ShadowEvidenceInterface,
)
from vibey.domain.engine.services.ledger import Ledger
from vibey.domain.engine.services.shadow_evidence import ShadowEvidence
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft
from vibey.infrastructure.engine.repositories.interfaces.postgres_design_ledger_interface import (
    PostgresDesignLedgerInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_ledger_repository_interface import (
    PostgresLedgerRepositoryInterface,
)


class PostgresDesignLedger(PostgresDesignLedgerInterface):
    def __init__(
        self,
        ledger: PostgresLedgerRepositoryInterface,
        *,
        correlation: DeliveryCorrelationInterface = Correlation.delivery_correlation(),
        shadow: ShadowEvidenceInterface = ShadowEvidence(),
    ) -> None:
        self._shadow = shadow
        self._ledger = ledger
        self._correlation = correlation

    async def append(
        self,
        project_id: UUID,
        cycle: int,
        job_id: UUID | None,
        engine_id: EngineId | None,
        event: DesignEvent,
    ) -> None:
        payload = dict(event.payload)
        await self._ledger.append(
            LedgerEventDraft(
                project_id=project_id,
                cycle=cycle,
                phase=Phase.DESIGN,
                kind=event.kind,
                engine_id=engine_id,
                job_id=job_id,
                causation_id=None,
                correlation_id=self._correlation.for_project(project_id).value,
                provenance=event.provenance,
                produced_at=event.produced_at,
                payload=payload,
                digest=Ledger.digest_event(payload),
            )
        )

    async def all_for_project(self, project_id: UUID) -> tuple[DesignEvent, ...]:
        """The DESIGN-phase events, as the design handlers read them.

        A kind this vibey does not know is left out (vibey#275): no design handler
        could act on it, and a `DesignEvent` is also what the design handlers
        append, so it carries only kinds vibey can write. The same goes for a
        provenance this vibey does not know (vibey#287): a trust class it cannot
        rate is not one it can hand a design handler as though it were one of its
        own. A phase it does not know is not DESIGN, so the phase test already
        leaves that out. The row itself stays in the ledger and in every full
        ledger handed on.

        Shadow-mode evidence is left out too (ADR-0141): a DESIGN prompt built from it
        would not be shadow mode.
        """
        events = await self._ledger.all_for_project(project_id)
        return tuple(
            DesignEvent(
                kind=event.kind,
                provenance=event.provenance,
                produced_at=event.produced_at,
                payload=event.payload,
            )
            for event in events
            if event.phase is Phase.DESIGN
            and isinstance(event.kind, EventKind)
            and isinstance(event.provenance, Provenance)
            and not self._shadow.is_shadow(event.kind, event.payload)
        )
