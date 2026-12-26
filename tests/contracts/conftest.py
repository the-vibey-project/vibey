# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Shared fixtures for contract tests.

A contract runs each case on the in-memory fake in the default tier and on
PostgreSQL in the integration tier: parametrize a fixture over `backends()`. A
surface contract also runs on `lane`, the queued transport in process, which needs
no service either.
"""

import getpass
import os
from collections.abc import AsyncIterator, Mapping
from dataclasses import fields
from pathlib import Path
from uuid import UUID, uuid4

import asyncpg
import pytest
import pytest_asyncio

from tests.db_roles import TestDatabaseRoles
from tests.infrastructure.db.migrated_database import MigratedDatabase
from vibey.domain.engine.models.bus_config import BusConfig
from vibey.domain.engine.models.project_config import ProjectConfig
from vibey.domain.engine.models.vibey_config import VibeyConfig
from vibey.infrastructure.bootstrap.services.async_engine_factory import AsyncEngineFactory
from vibey.infrastructure.engine.repositories.migration_catalog import MigrationCatalog
from vibey.infrastructure.engine.repositories.migrator import Migrator
from vibey.infrastructure.engine.services.direct_surface_factory import DirectSurfaceFactory
from vibey.infrastructure.engine.services.rabbit_mq_bus_adapter import RabbitMqBusAdapter

MIGRATIONS_DIR = MigrationCatalog.packaged().directory
_HERE = Path(__file__).resolve().parent
_NEEDS_NO_SERVICE = ("memory", "lane")


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    # A conftest's collection hook receives every collected item, not only its own
    # directory's, so mark only what lies here (#400).
    for item in items:
        if not item.path.resolve().is_relative_to(_HERE):
            continue
        spec = getattr(item, "callspec", None)
        # Membership by equality: some contracts parametrize over unhashable values.
        if spec is None or not any(v in _NEEDS_NO_SERVICE for v in spec.params.values()):
            item.add_marker(pytest.mark.integration)


def backends() -> list[object]:
    """The fake, always; PostgreSQL in the integration tier."""
    return ["memory", pytest.param("postgres", marks=pytest.mark.integration)]


def surface_backends() -> list[object]:
    """The in-memory surface, always; the real adapter in the integration tier."""
    return ["memory", pytest.param("real", marks=pytest.mark.integration)]


class RealSurface:
    """A surface's real adapter, built as `build_app` builds it, from
    `VIBEY_TEST_<TABLE>_<KEY>`: one variable per key of the surface's config table."""

    def __init__(self, environ: Mapping[str, str]) -> None:
        self._environ = environ

    def variable(self, table: str, key: str) -> str:
        return f"VIBEY_TEST_{table}_{key}".upper()

    def require(self, table: str, *keys: str) -> list[str]:
        """The values of `keys`; skips the test, naming the variables, when one is unset."""
        names = [self.variable(table, key) for key in keys]
        missing = [name for name in names if not self._environ.get(name)]
        if missing:
            pytest.skip(f"set {', '.join(missing)} to run the {table} contract for real")
        return [self._environ[name] for name in names]

    def build(self, table: str) -> object:
        """The adapter for `[table]`. A table set only in part fails, never falls back."""
        self.require(table, "smtp_host" if table == "email" else "url")
        default = VibeyConfig(project=ProjectConfig(name="contract"))
        section = getattr(default, table)
        values: dict[str, object] = {}
        for item in fields(section):
            raw = self._environ.get(self.variable(table, item.name))
            if raw:
                number = item.name in ("smtp_port", "book_id", "hybrid_concurrency")
                values[item.name] = int(raw) if number else raw
        configured = type(section)(**values)
        if isinstance(configured, BusConfig):
            assert configured.url and configured.username and configured.password
            return RabbitMqBusAdapter(
                url=configured.url,
                username=configured.username,
                password=configured.password,
                vhost=configured.vhost,
                timeout=default.surfaces.adapter_timeout_seconds,
            )
        config = VibeyConfig(project=default.project, **{table: configured})
        adapter: object = getattr(DirectSurfaceFactory(config), table)()
        assert not type(adapter).__name__.startswith("InMemory"), f"[{table}] is incomplete"
        return adapter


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
