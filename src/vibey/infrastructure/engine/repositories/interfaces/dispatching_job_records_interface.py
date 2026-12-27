# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `DispatchingJobRecords` adds to the job repository port; interfaces declare, they never consume."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

from vibey.application.engine.services.interfaces.job_repository_interface import (
    JobRepositoryInterface,
)

if TYPE_CHECKING:
    from vibey.application.engine.contracts.job_record import JobRecord
    from vibey.domain.engine.models.dispatch_snapshot import DispatchSnapshot
    from vibey.domain.engine.services.job_dispatch import JobDispatch


@runtime_checkable
class DispatchingJobRecordsInterface(JobRepositoryInterface, Protocol):
    async def ack_and_release(
        self, job_id: UUID, *, owner: str
    ) -> tuple[bool, tuple[JobDispatch, ...]]: ...

    async def claim_dispatched(
        self, dispatch: JobDispatch, *, owner: str, lease: timedelta
    ) -> JobRecord | None: ...

    async def snapshot(self, job_id: UUID) -> DispatchSnapshot | None: ...

    async def mark_dispatched(self, job_id: UUID, dispatch_seq: int) -> bool: ...

    async def sweep_lost(self, *, redispatch_after: timedelta, limit: int) -> int: ...

    async def park_dead_letter(self, dispatch: JobDispatch, *, delivery_limit: int) -> bool: ...
