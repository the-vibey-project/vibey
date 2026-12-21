# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Adapter between BUILD application events (raw EngineAdapter output) and
the durable event ledger. Translation lives here, not in application/,
because infrastructure/engines/tailer.py is off-limits to application/ under
the onion contract."""

from uuid import UUID

from vibey.application.engine.dto import EngineEvent
from vibey.domain.engine.engine import EngineId
from vibey.domain.engine.phase import Phase
from vibey.infrastructure.engine.db.ledger_repository import PostgresLedgerRepository
from vibey.infrastructure.engine.engines.tailer import translate_event


class PostgresBuildLedger:
    def __init__(self, ledger: PostgresLedgerRepository) -> None:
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
        draft = translate_event(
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
