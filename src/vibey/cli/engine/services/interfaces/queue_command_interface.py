# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable
from uuid import UUID


@runtime_checkable
class QueueCommandInterface(Protocol):
    """Runs `vibey queue bump`, `unbump` and `list` through the one priority service, and
    `reap` through the one queue reaper."""

    async def bump(
        self, job_id: UUID, *, project_id: UUID | None, source: str | None, as_json: bool
    ) -> None:
        """`project_id`, or the latest project."""
        ...

    async def unbump(
        self, job_id: UUID, *, project_id: UUID | None, source: str | None, as_json: bool
    ) -> None: ...

    async def list(self, project_id: UUID | None, *, as_json: bool) -> None:
        """`project_id`, or the latest project."""
        ...

    async def reap(self, project_id: UUID | None, *, dry_run: bool, as_json: bool) -> None:
        """One reaper pass for `project_id`, or the latest project; exits 1 unless every
        source was read and the broker policy verified."""
        ...
