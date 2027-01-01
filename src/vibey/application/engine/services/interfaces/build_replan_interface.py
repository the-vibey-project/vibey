# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Sending a BUILD plan back to be made again (`plan_review`)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.job_record import JobRecord


@runtime_checkable
class BuildReplanInterface(Protocol):
    async def replan(self, job: JobRecord, *, notes: str, by: str) -> tuple[str, ...]:
        """Cancel this cycle's plan and queue the next cycle's, which is told `notes`.
        `job` is the asking job and is left to finish. Returns what stands in the way;
        empty means it was done, now or by an earlier attempt."""
        ...
