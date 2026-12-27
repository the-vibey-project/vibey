# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `DispatchingJobRecords` adds to the job repository port; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.domain.engine.services.interfaces.job_dispatch_interface import (
        JobDispatchInterface,
    )


@runtime_checkable
class DispatchingJobRecordsInterface(Protocol):
    async def ack_and_release(
        self, job_id: UUID, *, owner: str
    ) -> tuple[bool, tuple[JobDispatchInterface, ...]]: ...
