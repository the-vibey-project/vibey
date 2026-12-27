# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Adapter between interactive-phase application events and the durable
event ledger. Defaults to REVIEW; the deploy stage set constructs additional
instances with their own phase so DEPLOY_* events are never mislabeled as
REVIEW in the append-only ledger."""

from collections.abc import Mapping
from datetime import UTC, datetime
from uuid import UUID

from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.services.correlation import Correlation
from vibey.domain.engine.services.interfaces.delivery_correlation_interface import (
    DeliveryCorrelationInterface,
)
from vibey.domain.engine.services.ledger import Ledger
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft
from vibey.infrastructure.engine.repositories.interfaces.postgres_ledger_repository_interface import (
    PostgresLedgerRepositoryInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_review_ledger_interface import (
    PostgresReviewLedgerInterface,
)


class PostgresReviewLedger(PostgresReviewLedgerInterface):
    def __init__(
        self,
        ledger: PostgresLedgerRepositoryInterface,
        *,
        phase: Phase = Phase.REVIEW,
        correlation: DeliveryCorrelationInterface = Correlation.delivery_correlation(),
    ) -> None:
        self._ledger = ledger
        self._phase = phase
        self._correlation = correlation

    async def all_for_project(self, project_id: UUID) -> tuple[LedgerEvent, ...]:
        return await self._ledger.all_for_project(project_id)

    async def append_event(
        self,
        project_id: UUID,
        cycle: int,
        job_id: UUID,
        kind: EventKind,
        payload: Mapping[str, object],
    ) -> None:
        p = dict(payload)
        await self._ledger.append(
            LedgerEventDraft(
                project_id=project_id,
                cycle=cycle,
                phase=self._phase,
                kind=kind,
                engine_id=None,
                job_id=job_id,
                causation_id=None,
                correlation_id=self._correlation.for_project(project_id).value,
                provenance=Provenance.TRUSTED,
                produced_at=datetime.now(UTC),
                payload=p,
                digest=Ledger.digest_event(p),
            )
        )
