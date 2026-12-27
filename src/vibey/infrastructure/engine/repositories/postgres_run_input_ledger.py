# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Records a run input on the append-only ledger: its digest, kind and size, never its content
(SP-LOOPS Phase 3; design Decision 6).

An add is a person's act outside any job, so its event has no job; the event recording what a
BUILD run was given carries that run's job id (fix round 2, N6). Neither has an engine or a
causing run; both are BUILD-phase events because BUILD runs are what inputs are given to. Translation goes
through `translate_event`, the same one every BUILD event goes through. Declared by
`interfaces/run_input_ledger_interface.py::PostgresRunInputLedgerInterface`.
"""

from __future__ import annotations

from typing import Final
from uuid import UUID

from vibey.application.engine.contracts.engine_event import EngineEvent
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.models.recorded_inputs import RecordedInputs
from vibey.domain.engine.services.correlation import Correlation
from vibey.domain.engine.services.input_ledger import InputLedger
from vibey.domain.engine.services.interfaces.delivery_correlation_interface import (
    DeliveryCorrelationInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_ledger_repository_interface import (
    PostgresLedgerRepositoryInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_run_input_ledger_interface import (
    PostgresRunInputLedgerInterface,
)
from vibey.infrastructure.engine.services.tailer import Tailer


class PostgresRunInputLedger(PostgresRunInputLedgerInterface):
    """Declared by `interfaces/run_input_ledger_interface.py::PostgresRunInputLedgerInterface`."""

    ADDED_TYPES: Final = (InputLedger.ADDED_ARTIFACT_TYPE, InputLedger.FAILED_ARTIFACT_TYPE)

    """The artifact types that say which inputs exist: an add, and the correction of one whose row
was never written. A repair rewrites an object and adds no row, so it is not one of them."""

    def __init__(
        self,
        ledger: PostgresLedgerRepositoryInterface,
        *,
        correlation: DeliveryCorrelationInterface = Correlation.delivery_correlation(),
    ) -> None:
        self._ledger = ledger
        self._correlation = correlation

    async def record(
        self, *, project_id: UUID, cycle: int, event: EngineEvent, job_id: UUID | None = None
    ) -> None:
        draft = Tailer.translate_event(
            event,
            project_id=project_id,
            cycle=cycle,
            phase=Phase.BUILD,
            engine_id=None,
            job_id=job_id,
            correlation_id=self._correlation.for_project(project_id).value,
            provenance=Provenance.TRUSTED,
        )
        if draft is None:
            raise ValueError(f"the ledger has no event kind {event.kind!r}; nothing was recorded")
        await self._ledger.append(draft)

    async def added(self, project_id: UUID) -> RecordedInputs:
        events = await self._ledger.artifacts_of_type(
            project_id, PostgresRunInputLedger.ADDED_TYPES
        )
        return InputLedger.input_ledger().recorded((event.seq, event.payload) for event in events)
