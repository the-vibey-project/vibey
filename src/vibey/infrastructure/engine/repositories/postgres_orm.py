# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The one way vibey reaches PostgreSQL: connections, transactions and sessions.

Every repository reaches PostgreSQL through here with SQLAlchemy Core or ORM
statements. What still names the driver is listed in `.importlinter`, and
`tests/meta/test_raw_sql_budget.py` counts the SQL text left.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import (
    AsyncConnection,
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
)

from vibey.infrastructure.bootstrap.services.async_engine_factory import AsyncEngineFactory
from vibey.infrastructure.bootstrap.services.interfaces.async_engine_factory_interface import (
    AsyncEngineFactoryInterface,
)
from vibey.infrastructure.engine.models.unsupported_database_url import UnsupportedDatabaseUrl
from vibey.infrastructure.engine.repositories.append_only_guard import AppendOnlyGuard
from vibey.infrastructure.engine.repositories.interfaces.append_only_guard_interface import (
    AppendOnlyGuardInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_orm_interface import (
    PostgresOrmInterface,
)


class PostgresOrm(PostgresOrmInterface):
    """Own the async engine for the mapped schema.

    ``PostgresOrm`` does not run migrations or call ``SQLModel.metadata.create_all``.
    ``build_app`` remains the only composition path for the checked, forward-only
    migration runner.
    """

    def __init__(
        self, engine: AsyncEngine, *, guard: AppendOnlyGuardInterface | None = None
    ) -> None:
        (AppendOnlyGuard() if guard is None else guard).install(engine)
        self._engine = engine
        self._sessions = async_sessionmaker(engine, expire_on_commit=False)

    @classmethod
    def from_dsn(
        cls,
        dsn: str,
        *,
        echo: bool = False,
        pool_size: int = 10,
        max_overflow: int = 0,
        engines: AsyncEngineFactoryInterface | None = None,
    ) -> PostgresOrm:
        factory = AsyncEngineFactory() if engines is None else engines
        if not factory.url(dsn).startswith("postgresql+asyncpg://"):
            raise UnsupportedDatabaseUrl(dsn)
        return cls(factory.create(dsn, echo=echo, pool_size=pool_size, max_overflow=max_overflow))

    @asynccontextmanager
    async def connect(self) -> AsyncIterator[AsyncConnection]:
        async with self._engine.connect() as conn:
            yield conn

    @asynccontextmanager
    async def transaction(self) -> AsyncIterator[AsyncConnection]:
        async with self._engine.begin() as conn:
            yield conn

    @asynccontextmanager
    async def autocommit(self) -> AsyncIterator[AsyncConnection]:
        async with self._engine.connect() as conn:
            yield await conn.execution_options(isolation_level="AUTOCOMMIT")

    @property
    def engine(self) -> AsyncEngine:
        return self._engine

    @asynccontextmanager
    async def session(self) -> AsyncIterator[AsyncSession]:
        async with self._sessions() as session:
            yield session

    async def dispose(self) -> None:
        await self._engine.dispose()
