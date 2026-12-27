# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `DispatchingJobRecords` adds to the job repository port; interfaces declare, they never consume.

A dispatch taken as an argument is typed `Any`, since the implementations take the concrete
`JobDispatch`, which an interface may not import.
"""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable
from uuid import UUID

from vibey.application.engine.services.interfaces.job_repository_interface import (
    JobRepositoryInterface,
)

if TYPE_CHECKING:
    from vibey.application.engine.contracts.job_record import JobRecord
    from vibey.domain.engine.models.dispatch_snapshot import DispatchSnapshot
    from vibey.domain.engine.services.interfaces.job_dispatch_interface import (
        JobDispatchInterface,
    )


@runtime_checkable
class DispatchingJobRecordsInterface(JobRepositoryInterface, Protocol):
    async def ack_and_release(
        self, job_id: UUID, *, owner: str
    ) -> tuple[bool, tuple[JobDispatchInterface, ...]]: ...

    async def claim_dispatched(
        self, dispatch: Any, *, owner: str, lease: timedelta
    ) -> JobRecord | None: ...

    async def snapshot(self, job_id: UUID) -> DispatchSnapshot | None: ...

    async def mark_dispatched(self, job_id: UUID, dispatch_seq: int) -> bool: ...

    async def sweep_lost(self, *, redispatch_after: timedelta, limit: int) -> int: ...

    async def park_dead_letter(self, dispatch: Any, *, delivery_limit: int) -> bool: ...
