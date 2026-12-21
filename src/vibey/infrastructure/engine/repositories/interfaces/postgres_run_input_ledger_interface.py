# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `PostgresRunInputLedger` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.contracts.engine_event import EngineEvent
    from vibey.domain.engine.models.recorded_inputs import RecordedInputs


@runtime_checkable
class PostgresRunInputLedgerInterface(Protocol):
    async def record(
        self, *, project_id: UUID, cycle: int, event: EngineEvent, job_id: UUID | None = ...
    ) -> None: ...

    async def added(self, project_id: UUID) -> RecordedInputs: ...
