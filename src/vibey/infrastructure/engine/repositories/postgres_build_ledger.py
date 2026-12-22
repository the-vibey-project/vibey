# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Adapter between BUILD application events (raw EngineAdapter output) and
the durable event ledger. Translation lives here, not in application/,
because infrastructure/engines/tailer.py is off-limits to application/ under
the onion contract."""

from uuid import UUID

from vibey.application.engine.contracts.engine_event import EngineEvent
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.phase import Phase
from vibey.infrastructure.engine.repositories.interfaces.postgres_build_ledger_interface import (
    PostgresBuildLedgerInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_ledger_repository_interface import (
    PostgresLedgerRepositoryInterface,
)
from vibey.infrastructure.engine.services.tailer import Tailer


class PostgresBuildLedger(PostgresBuildLedgerInterface):
    def __init__(self, ledger: PostgresLedgerRepositoryInterface) -> None:
        self._ledger = ledger

    async def record(
        self,
        *,
        project_id: UUID,
        cycle: int,
        job_id: UUID,
        engine_id: EngineId | None,
        correlation_id: UUID,
        causation_id: UUID | None = None,
        event: EngineEvent,
    ) -> None:
        draft = Tailer.translate_event(
            event,
            project_id=project_id,
            cycle=cycle,
            phase=Phase.BUILD,
            engine_id=engine_id,
            job_id=job_id,
            correlation_id=correlation_id,
            causation_id=causation_id,
        )
        if draft is not None:
            await self._ledger.append(draft)
