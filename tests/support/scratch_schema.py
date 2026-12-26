# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""An empty `public` schema for a test, and the worker database put back afterwards.

A worker's database is migrated and granted once, when it is cloned from the template,
and every test on that worker shares it. A fixture that drops `public` to start from
nothing and leaves it that way hands the next test an empty database, so whether that
test passes depends on what ran before it (vibey#1961).
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import asyncpg

from tests.db_roles import TestDatabaseRoles


class ScratchSchema:
    """One worker database, emptied for the length of a block."""

    def __init__(self, owner_dsn: str, roles: TestDatabaseRoles, migrations_dir: object) -> None:
        self._dsn = owner_dsn
        self._roles = roles
        self._migrations_dir = migrations_dir

    @asynccontextmanager
    async def emptied(self) -> AsyncIterator[None]:
        """Empty on the way in; migrated and granted on the way out, however the block ends."""
        await self._empty()
        try:
            yield
        finally:
            # Emptied again first: a block may leave a half-migrated or tampered schema,
            # which migrating on top of would not repair.
            await self._empty()
            await self._roles.restore(self._dsn, self._migrations_dir)

    async def _empty(self) -> None:
        conn = await asyncpg.connect(self._dsn)
        try:
            await conn.execute("DROP SCHEMA IF EXISTS public CASCADE")
            await conn.execute("CREATE SCHEMA public")
        finally:
            await conn.close()
