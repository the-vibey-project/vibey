# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`PostgresMigrator.apply_url`: one unpooled engine per run, always disposed (#603)."""

from types import SimpleNamespace

import asyncpg
import pytest
from sqlalchemy.pool import NullPool

from vibey.infrastructure.bootstrap.services.async_engine_factory import AsyncEngineFactory
from vibey.infrastructure.engine.models.migration_checksum_error import MigrationChecksumError
from vibey.infrastructure.engine.repositories.migration_catalog import MigrationCatalog
from vibey.infrastructure.engine.repositories.migrator import Migrator
from vibey.infrastructure.engine.repositories.postgres_migrator import PostgresMigrator


class RecordingEngines:
    """Builds real engines, remembering how each was asked for and whether it went."""

    def __init__(self) -> None:
        self.options: list[dict[str, object]] = []
        self.disposed = 0

    def create(self, dsn: str, **options: object) -> SimpleNamespace:
        self.options.append(options)
        engine = AsyncEngineFactory().create(dsn, **options)

        async def dispose() -> None:
            self.disposed += 1
            await engine.dispose()

        return SimpleNamespace(connect=engine.connect, dispose=dispose)


def _migrations() -> tuple:  # type: ignore[type-arg]
    return Migrator.discover_migrations(MigrationCatalog.packaged().directory)


async def test_a_url_migrates_an_empty_database_on_one_unpooled_engine(
    pg_conn: asyncpg.Connection, database_url: str
) -> None:
    engines = RecordingEngines()

    applied = await PostgresMigrator(engines=engines).apply_url(database_url, _migrations())

    assert applied == tuple(m.version for m in _migrations())
    assert engines.options == [{"poolclass": NullPool}]
    assert engines.disposed == 1
    assert await pg_conn.fetchval("SELECT to_regclass('public.event')") is not None
    assert await Migrator.apply_migrations(database_url, _migrations()) == ()


async def test_a_failed_run_still_disposes_the_engine(
    pg_conn: asyncpg.Connection, database_url: str
) -> None:
    await Migrator.apply_migrations(database_url, _migrations())
    await pg_conn.execute("UPDATE schema_migration SET checksum = 'edited'")
    engines = RecordingEngines()

    with pytest.raises(MigrationChecksumError):
        await PostgresMigrator(engines=engines).apply_url(database_url, _migrations())
    assert engines.disposed == 1


async def test_a_connector_opens_the_driver_connection(
    pg_conn: asyncpg.Connection, database_url: str
) -> None:
    """`vibey migrate`'s passwords come from its connector (a password file), which a URL
    alone would not read."""
    dialled: list[str] = []

    async def connect(dsn: str) -> asyncpg.Connection:
        dialled.append(dsn)
        return await asyncpg.connect(dsn)

    applied = await PostgresMigrator().apply_url(database_url, _migrations(), connect=connect)

    assert applied == tuple(m.version for m in _migrations())
    assert dialled == [database_url]
