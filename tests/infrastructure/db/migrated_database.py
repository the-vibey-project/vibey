# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""One migrated database, reachable as an asyncpg pool and as the ORM seam."""

from typing import Any

import asyncpg
from sqlalchemy.ext.asyncio import AsyncEngine

from vibey.infrastructure.engine.repositories.postgres_orm import PostgresOrm


class MigratedDatabase(PostgresOrm):
    """Test-only. Repositories that already take the ORM seam, and repositories and
    assertions that still use an asyncpg pool, share one migrated database while they
    move one at a time. Production code never sees it.
    """

    def __init__(self, pool: asyncpg.Pool, engine: AsyncEngine) -> None:
        super().__init__(engine)
        self._asyncpg_pool = pool

    def acquire(self, *args: Any, **kwargs: Any) -> Any:
        return self._asyncpg_pool.acquire(*args, **kwargs)

    async def release(self, conn: Any) -> None:
        await self._asyncpg_pool.release(conn)

    async def fetch(self, *args: Any) -> Any:
        return await self._asyncpg_pool.fetch(*args)

    async def fetchrow(self, *args: Any) -> Any:
        return await self._asyncpg_pool.fetchrow(*args)

    async def fetchval(self, *args: Any) -> Any:
        return await self._asyncpg_pool.fetchval(*args)

    async def execute(self, *args: Any) -> Any:
        return await self._asyncpg_pool.execute(*args)

    def get_max_size(self) -> int:
        return int(self._asyncpg_pool.get_max_size())

    async def close(self) -> None:
        await self._asyncpg_pool.close()
        await self.dispose()
