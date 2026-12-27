# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
import getpass
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from uuid import UUID

import asyncpg
import pytest
import pytest_asyncio
from sqlalchemy import insert

from tests.db_roles import TestDatabaseRoles
from tests.fakes.db import InMemoryOrm
from tests.fakes.sql_replay import RecordingOrm, ReplayOrm, SchemaDigest, SqlTranscript
from tests.infrastructure.db.migrated_database import MigratedDatabase
from tests.infrastructure.db.query_counter import QueryCounter
from vibey.infrastructure.bootstrap.services.async_engine_factory import AsyncEngineFactory
from vibey.infrastructure.engine.repositories.interfaces.postgres_orm_interface import (
    PostgresOrmInterface,
)
from vibey.infrastructure.engine.repositories.migration_catalog import MigrationCatalog
from vibey.infrastructure.engine.repositories.migrator import Migrator
from vibey.infrastructure.engine.repositories.orm_tables import OrmTables

MIGRATIONS_DIR = MigrationCatalog.packaged().directory
_HERE = Path(__file__).resolve().parent
TRANSCRIPTS = _HERE.parents[1] / "fixtures" / "sql_transcripts"


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    # A conftest's collection hook receives every collected item, not only its own
    # directory's, so mark only what lies here (#400).
    # An item run over the in-memory database needs no service, so it is not marked (#437).
    for item in items:
        callspec = getattr(item, "callspec", None)
        parameters = {} if callspec is None else callspec.params
        in_memory = (
            parameters.get("database") == "memory" or parameters.get("recording") == "replay"
        )
        if item.path.resolve().is_relative_to(_HERE) and not in_memory:
            item.add_marker(pytest.mark.integration)


@pytest.fixture(
    params=["memory", pytest.param("postgres", marks=pytest.mark.integration)],
)
def database(request: pytest.FixtureRequest) -> str:
    """Which database a test over the `orm` fixture runs on."""
    return str(request.param)


@pytest.fixture
def database_url() -> str:
    """This worker's database URL, read when a test runs and never at import.

    Point pytest straight at this directory and this conftest becomes an
    initial conftest. Pytest imports it before the root conftest's
    ``pytest_configure`` repoints ``VIBEY_TEST_DATABASE_URL`` at the worker's
    clone. A module-level read then captured the controller's database, and
    every xdist worker shared it, dropping ``public`` from under the others.
    """
    return os.environ.get(
        "VIBEY_TEST_DATABASE_URL",
        f"postgresql://{getpass.getuser()}@localhost:5432/vibey_test",
    )


@pytest_asyncio.fixture
async def pg_conn(database_url: str) -> AsyncIterator[asyncpg.Connection]:
    conn = await asyncpg.connect(database_url)
    await conn.execute("DROP SCHEMA public CASCADE")
    await conn.execute("CREATE SCHEMA public")
    try:
        yield conn
    finally:
        await conn.close()


@pytest_asyncio.fixture
async def pg_pool(database_url: str) -> AsyncIterator[asyncpg.Pool]:
    pool = await asyncpg.create_pool(database_url, min_size=1, max_size=10)
    assert pool is not None
    async with pool.acquire() as conn:
        await conn.execute("DROP SCHEMA public CASCADE")
        await conn.execute("CREATE SCHEMA public")
    try:
        yield pool
    finally:
        await pool.close()


@pytest_asyncio.fixture
async def owner_pool(pg_pool: asyncpg.Pool, database_url: str) -> asyncpg.Pool:
    """The migrated schema, as its owner: for setting up or inspecting state the
    application itself never touches."""
    migrations = Migrator.discover_migrations(MIGRATIONS_DIR)
    await Migrator.apply_migrations(database_url, migrations)
    async with pg_pool.acquire() as conn:
        await TestDatabaseRoles.from_environ(os.environ).grant(conn)
    return pg_pool


@asynccontextmanager
async def _application_database(
    owner: asyncpg.Pool, database_url: str
) -> AsyncIterator[MigratedDatabase]:
    """The migrated schema, as the application role -- the grants production runs
    under (ADR-0055). Both an asyncpg pool and the ORM seam."""
    roles = TestDatabaseRoles.from_environ(os.environ)
    dsn = roles.app_dsn(database_url) if roles.split else database_url
    # Unsplit, the owner's pool is the application's, and its fixture closes it.
    pool = owner
    if roles.split:
        pool = await asyncpg.create_pool(dsn, min_size=1, max_size=10)
    assert pool is not None
    engine = AsyncEngineFactory().create(dsn, pool_size=5, max_overflow=5)
    try:
        yield MigratedDatabase(pool, engine)
    finally:
        await engine.dispose()
        if roles.split:
            await pool.close()


@pytest_asyncio.fixture
async def migrated_pool(
    owner_pool: asyncpg.Pool, database_url: str
) -> AsyncIterator[MigratedDatabase]:
    """The migrated schema, so a repository query that needs an undeclared privilege
    fails here."""
    async with _application_database(owner_pool, database_url) as migrated:
        yield migrated


@asynccontextmanager
async def _fresh_application_database(database_url: str) -> AsyncIterator[MigratedDatabase]:
    """An empty, migrated schema, as the application role."""
    owner = await asyncpg.create_pool(database_url, min_size=1, max_size=10)
    assert owner is not None
    try:
        async with owner.acquire() as conn:
            await conn.execute("DROP SCHEMA public CASCADE")
            await conn.execute("CREATE SCHEMA public")
        await Migrator.apply_migrations(database_url, Migrator.discover_migrations(MIGRATIONS_DIR))
        async with owner.acquire() as conn:
            await TestDatabaseRoles.from_environ(os.environ).grant(conn)
        async with _application_database(owner, database_url) as migrated:
            yield migrated
    finally:
        await owner.close()


@pytest_asyncio.fixture
async def orm(database: str, database_url: str) -> AsyncIterator[PostgresOrmInterface]:
    """The ORM seam, in memory and against PostgreSQL."""
    if database == "memory":
        yield InMemoryOrm()
        return
    async with _fresh_application_database(database_url) as migrated:
        yield migrated


@pytest.fixture(
    params=["replay", pytest.param("postgres", marks=pytest.mark.integration)],
)
def recording(request: pytest.FixtureRequest) -> str:
    """Whether a test over `sql_orm` hears a transcript or PostgreSQL itself."""
    return str(request.param)


@pytest_asyncio.fixture
async def sql_orm(
    recording: str, request: pytest.FixtureRequest, database_url: str
) -> AsyncIterator[PostgresOrmInterface]:
    """For SQL only PostgreSQL can evaluate: replayed from
    `tests/fixtures/sql_transcripts/<test name>.json`, which the `postgres` parameter
    rewrites when `VIBEY_TEST_RECORD_SQL=1` (#438)."""
    path = TRANSCRIPTS / f"{request.node.originalname}.json"
    if recording == "replay":
        if not path.is_file():
            pytest.fail(f"no transcript {path.name}; record it with VIBEY_TEST_RECORD_SQL=1")
        replay = ReplayOrm(SqlTranscript.load(path))
        yield replay
        assert list(replay.unplayed) == [], "recorded statements were never issued"
        return
    async with _fresh_application_database(database_url) as migrated:
        if os.environ.get("VIBEY_TEST_RECORD_SQL") != "1":
            yield migrated
            return
        transcript = SqlTranscript(SchemaDigest.current())
        yield RecordingOrm(migrated, transcript)
        transcript.dump(path)


@pytest_asyncio.fixture
async def orm_project_id(orm: PostgresOrmInterface) -> UUID:
    """`project_id`, made through the seam so it exists on either database."""
    projects = OrmTables().table("project")
    statement = (
        insert(projects)
        .values(name="demo", repo_path="/tmp/demo", config={})
        .returning(projects.c["id"])
    )
    async with orm.transaction() as conn:
        return UUID(str((await conn.execute(statement)).scalar_one()))


@pytest_asyncio.fixture
async def sql_project_id(sql_orm: PostgresOrmInterface) -> UUID:
    """`orm_project_id` over `sql_orm`: the database's id, replayed with its answers."""
    projects = OrmTables().table("project")
    statement = (
        insert(projects)
        .values(name="demo", repo_path="/tmp/demo", config={})
        .returning(projects.c["id"])
    )
    async with sql_orm.transaction() as conn:
        return UUID(str((await conn.execute(statement)).scalar_one()))


@pytest_asyncio.fixture
async def project_id(migrated_pool: MigratedDatabase) -> UUID:
    async with migrated_pool.acquire() as conn:
        pid = await conn.fetchval(
            "INSERT INTO project (name, repo_path, config) VALUES ($1, $2, $3::jsonb) RETURNING id",
            "demo",
            "/tmp/demo",
            "{}",
        )
        assert pid is not None
        return UUID(str(pid))


@pytest.fixture
def query_counter() -> QueryCounter:
    """Counts the SQL statements a block sends through a pool (see query_counter.py)."""
    return QueryCounter()
