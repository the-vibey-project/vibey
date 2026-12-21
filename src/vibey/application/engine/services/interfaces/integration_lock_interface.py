# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable
from uuid import UUID


@runtime_checkable
class IntegrationLockInterface(Protocol):
    """Serializes concurrent ``build.integrate`` jobs for one
    (project, cycle): the integration branch is a single shared git ref,
    so two workers merging into it at once corrupt each other. A failed
    ``try_acquire`` means another worker holds the branch -- the job
    defers and retries, it never blocks a worker thread waiting."""

    async def try_acquire(self, project_id: UUID, cycle: int) -> bool: ...

    async def release(self, project_id: UUID, cycle: int) -> None: ...
