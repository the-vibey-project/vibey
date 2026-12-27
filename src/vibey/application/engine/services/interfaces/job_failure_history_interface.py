# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.job_record import JobRecord


@runtime_checkable
class JobFailureHistoryInterface(Protocol):
    """A job's failures, one `JobFailed` event each."""

    async def record(self, job: JobRecord, signature: Any, *, detail: str) -> None:
        """Append one `JobFailed` event for this run of the job's handler."""
        ...

    async def recent(self, job: JobRecord, *, limit: int) -> tuple[Any, ...]:
        """The job's last `limit` recorded failures, newest first."""
        ...
