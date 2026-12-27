# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `PostgresAdvisoryLock` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable
from uuid import UUID


@runtime_checkable
class PostgresAdvisoryLockInterface(Protocol):
    @staticmethod
    def lock_key(project_id: UUID, cycle: int) -> int:
        """A stable signed-64-bit key for pg advisory locks, namespaced so it can never collide with any other advisory-lock use in the database."""
        ...

    async def try_acquire(self, project_id: UUID, cycle: int) -> bool: ...

    async def release(self, project_id: UUID, cycle: int) -> None: ...
