# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Shared fixtures for contract tests.

A contract runs each case on the in-memory fake in the default tier and on
PostgreSQL in the integration tier: parametrize a fixture over `backends()`.
"""

import getpass
import os
from collections.abc import AsyncIterator
from pathlib import Path
from uuid import UUID, uuid4

import asyncpg
import pytest
import pytest_asyncio

from tests.db_roles import TestDatabaseRoles
from tests.infrastructure.db.migrated_database import MigratedDatabase
from vibey.infrastructure.bootstrap.services.async_engine_factory import AsyncEngineFactory
from vibey.infrastructure.engine.repositories.migration_catalog import MigrationCatalog
from vibey.infrastructure.engine.repositories.migrator import Migrator

MIGRATIONS_DIR = MigrationCatalog.packaged().directory
_HERE = Path(__file__).resolve().parent


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    # A conftest's collection hook receives every collected item, not only its own
    # directory's, so mark only what lies here (#400).
    for item in items:
        if not item.path.resolve().is_relative_to(_HERE):
            continue
        spec = getattr(item, "callspec", None)
        if spec is None or "memory" not in spec.params.values():
            item.add_marker(pytest.mark.integration)


def backends() -> list[object]:
    """The fake, always; PostgreSQL in the integration tier."""
    return ["memory", pytest.param("postgres", marks=pytest.mark.integration)]


class NewProject:
    """A project id the backend accepts: a row in PostgreSQL, any id in memory."""

    def __init__(self, database: MigratedDatabase | None) -> None:
        self._database = database

    async def __call__(self) -> UUID:
        if self._database is None:
            return uuid4()
        name = f"contract-{uuid4()}"
        pid = await self._database.fetchval(
            "INSERT INTO project (name, repo_path, config) VALUES ($1, $2, '{}'::jsonb) "
            "RETURNING id",
            name,
            f"/tmp/{name}",
        )
        return UUID(str(pid))


@pytest.fixture(params=backends())
def database(request: pytest.FixtureRequest) -> MigratedDatabase | None:
    """None for the in-memory backend, which therefore never touches a server."""
    if request.param == "memory":
        return None
    found: MigratedDatabase = request.getfixturevalue("migrated_pool")
    return found


@pytest.fixture
def new_project(database: MigratedDatabase | None) -> NewProject:
    return NewProject(database)


@pytest.fixture
def database_url() -> str:
    """This worker's database URL, read when a test runs and never at import.

    ``pytest tests/contracts -n N`` makes this an initial conftest, imported
    before the root conftest's ``pytest_configure`` repoints
    ``VIBEY_TEST_DATABASE_URL`` at the worker's clone. A module-level read
    there captured the controller's database for every worker.
    """
    return os.environ.get(
        "VIBEY_TEST_DATABASE_URL",
        f"postgresql://{getpass.getuser()}@localhost:5432/vibey_test",
    )


@pytest_asyncio.fixture
async def migrated_pool(database_url: str) -> AsyncIterator[MigratedDatabase]:
    """Migrated as the owner; handed out as the application role (ADR-0055)."""
    roles = TestDatabaseRoles.from_environ(os.environ)
    owner = await asyncpg.connect(database_url)
    try:
        await owner.execute("DROP SCHEMA public CASCADE")
        await owner.execute("CREATE SCHEMA public")
        await Migrator.apply_migrations(database_url, Migrator.discover_migrations(MIGRATIONS_DIR))
        await roles.grant(owner)
    finally:
        await owner.close()
    dsn = roles.app_dsn(database_url)
    pool = await asyncpg.create_pool(dsn, min_size=1, max_size=5)
    assert pool is not None
    engine = AsyncEngineFactory().create(dsn, pool_size=5, max_overflow=5)
    try:
        yield MigratedDatabase(pool, engine)
    finally:
        await pool.close()
        await engine.dispose()


@pytest_asyncio.fixture
async def project_id(migrated_pool: MigratedDatabase) -> UUID:
    async with migrated_pool.acquire() as conn:
        pid = await conn.fetchval(
            "INSERT INTO project (name, repo_path, config) VALUES ($1, $2, $3::jsonb) RETURNING id",
            "contract-test",
            "/tmp/contract",
            "{}",
        )
        assert pid is not None
        return UUID(str(pid))
