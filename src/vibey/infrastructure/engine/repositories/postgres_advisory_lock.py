# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Postgres advisory lock scoped to (project_id, cycle) -- the
IntegrationLock implementation that lets multiple workers safely share one
integration branch.

Session-level advisory locks live on the connection that took them, so a
held lock keeps an autocommit connection of the ORM seam open, on an
``AsyncExitStack``, until release. That is deliberate: handing it back
would silently drop the lock the moment another query reused the session,
and autocommit keeps the holder from sitting "idle in transaction" while a
worker integrates. try_acquire never blocks (``pg_try_advisory_lock``) --
contention is the caller's cue to defer the job, not to wait.
"""

from __future__ import annotations

import hashlib
from contextlib import AsyncExitStack
from uuid import UUID

from sqlalchemy import BigInteger, func, literal
from sqlalchemy.ext.asyncio import AsyncConnection
from sqlalchemy.sql import Select, select

from vibey.infrastructure.engine.repositories.interfaces.postgres_advisory_lock_interface import (
    PostgresAdvisoryLockInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_orm_interface import (
    PostgresOrmInterface,
)


class PostgresAdvisoryLock(PostgresAdvisoryLockInterface):
    @staticmethod
    def lock_key(project_id: UUID, cycle: int) -> int:
        """A stable signed-64-bit key for pg advisory locks, namespaced so it
        can never collide with any other advisory-lock use in the database."""
        digest = hashlib.sha256(f"vibey.integrate:{project_id}:{cycle}".encode()).digest()
        return int.from_bytes(digest[:8], "big", signed=True)

    def __init__(self, orm: PostgresOrmInterface) -> None:
        self._orm = orm
        self._held: dict[tuple[UUID, int], tuple[AsyncExitStack, AsyncConnection]] = {}

    async def try_acquire(self, project_id: UUID, cycle: int) -> bool:
        key = (project_id, cycle)
        if key in self._held:
            # Another loop sharing this instance holds the branch; treat
            # it as contention rather than silently re-entering.
            return False
        stack = AsyncExitStack()
        conn = await stack.enter_async_context(self._orm.autocommit())
        if not await conn.scalar(self._call("pg_try_advisory_lock", project_id, cycle)):
            await stack.aclose()
            return False
        self._held[key] = (stack, conn)
        return True

    async def release(self, project_id: UUID, cycle: int) -> None:
        held = self._held.pop((project_id, cycle), None)
        if held is None:
            return
        stack, conn = held
        try:
            await conn.scalar(self._call("pg_advisory_unlock", project_id, cycle))
        finally:
            await stack.aclose()

    def _call(self, function: str, project_id: UUID, cycle: int) -> Select[tuple[object]]:
        # Bound as BigInteger: the asyncpg dialect binds a bare int as int4,
        # which a 64-bit key does not fit.
        key = literal(PostgresAdvisoryLock.lock_key(project_id, cycle), BigInteger())
        return select(getattr(func, function)(key))
