# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What rotation reads and writes of a project's ledger; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.contracts.job_record import JobRecord


@runtime_checkable
class LedgerRotationRecordInterface(Protocol):
    async def latest_seq(self, project_id: UUID) -> int:
        """The newest seq on the project's ledger, 0 when it has none."""
        ...

    async def sealed_through(self, project_id: UUID) -> int:
        """The last seq any stored segment of the project holds, 0 when it has none."""
        ...

    async def sealed_recorded(self, project_id: UUID, segment_digest: str) -> bool:
        """Whether the ledger already says the segment with this digest was sealed."""
        ...

    async def record_sealed(self, job: JobRecord, payload: Mapping[str, object]) -> None:
        """Append `LedgerSegmentSealed` on behalf of `job`."""
        ...
