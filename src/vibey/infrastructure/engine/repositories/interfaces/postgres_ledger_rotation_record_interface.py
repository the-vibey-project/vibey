# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `PostgresLedgerRotationRecord` offers; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.contracts.job_record import JobRecord


@runtime_checkable
class PostgresLedgerRotationRecordInterface(Protocol):
    async def latest_seq(self, project_id: UUID) -> int: ...

    async def sealed_through(self, project_id: UUID) -> int: ...

    async def sealed_recorded(self, project_id: UUID, segment_digest: str) -> bool: ...

    async def record_sealed(self, job: JobRecord, payload: Mapping[str, object]) -> None: ...
