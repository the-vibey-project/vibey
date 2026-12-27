# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`PostgresMigrator` with no server (#437): what it asks, and what it does with the answer."""

from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy.exc import DBAPIError

from tests.fakes.orm import FakeEngines, FakeResult
from vibey.infrastructure.engine.models.invalid_migration_lock_timeout import (
    InvalidMigrationLockTimeout,
)
from vibey.infrastructure.engine.models.migration import Migration
from vibey.infrastructure.engine.models.migration_checksum_error import MigrationChecksumError
from vibey.infrastructure.engine.models.migration_inside_transaction import (
    MigrationInsideTransaction,
)
from vibey.infrastructure.engine.models.migration_lock_timeout import MigrationLockTimeout
from vibey.infrastructure.engine.repositories.postgres_migrator import PostgresMigrator

ONE = Migration(version="0001_a", path=Path("0001_a.sql"), sql="CREATE TABLE a ()", checksum="a")
TWO = Migration(version="0002_b", path=Path("0002_b.sql"), sql="CREATE TABLE b ()", checksum="b")


def _applied(*pairs: tuple[str, str]) -> FakeResult:
    return FakeResult([SimpleNamespace(version=v, checksum=c) for v, c in pairs])  # type: ignore[misc]


def _database_error(sqlstate: str) -> DBAPIError:
    original = Exception("no")
    original.sqlstate = sqlstate  # type: ignore[attr-defined]
    return DBAPIError("SELECT", {}, original)


def _locked(*after: FakeResult | BaseException) -> FakeEngines:
    """Engines whose first two statements take the lock."""
    return FakeEngines(FakeResult(), FakeResult(), *after)


@pytest.mark.parametrize("seconds", [-1.0, float("inf"), 3_000_000.0])
def test_an_unusable_lock_timeout_is_refused(seconds: float) -> None:
    with pytest.raises(InvalidMigrationLockTimeout):
        PostgresMigrator(lock_timeout_seconds=seconds)


def test_the_environment_names_the_lock_timeout() -> None:
    env = PostgresMigrator.LOCK_TIMEOUT_ENV

    assert PostgresMigrator.from_environ({}).lock_timeout_seconds == 300.0
    assert PostgresMigrator.from_environ({env: " 2.5 "}).lock_timeout_seconds == 2.5
    with pytest.raises(InvalidMigrationLockTimeout):
        PostgresMigrator.from_environ({env: "soon"})


async def test_a_pending_migration_is_applied_with_its_row_and_the_lock_released() -> None:
    engines = _locked(_applied(("0001_a", "a")))

    async def connect(dsn: str) -> None:
        return None

    applied = await PostgresMigrator(engines=engines).apply_url(  # type: ignore[arg-type]
        "postgresql://db",
        (ONE, TWO),
        connect=connect,  # type: ignore[arg-type]
    )

    assert applied == ("0002_b",)
    assert engines.connection.driver.scripts[-1] == TWO.sql
    assert "pg_advisory_unlock" in str(engines.connection.statements[-1])
    (engine,) = engines.engines
    assert engine.disposed and engines.connection.closed
    assert "async_creator" in engine.options
    assert engine.options["async_creator"]().close() is None  # type: ignore[operator]


async def test_check_only_applies_nothing() -> None:
    engines = _locked(_applied())

    async with PostgresMigrator(engines=engines).connected("dsn") as conn:  # type: ignore[arg-type]
        assert await PostgresMigrator().apply(conn, (ONE,), check_only=True) == ()


async def test_a_changed_applied_file_is_refused() -> None:
    engines = _locked(_applied(("0001_a", "changed")))

    with pytest.raises(MigrationChecksumError):
        await PostgresMigrator(engines=engines).apply_url("dsn", (ONE,))  # type: ignore[arg-type]

    assert "pg_advisory_unlock" in str(engines.connection.statements[-1])


async def test_apply_refuses_a_connection_already_in_a_transaction() -> None:
    engines = FakeEngines()
    engines.connection.transacting = True

    with pytest.raises(MigrationInsideTransaction):
        await PostgresMigrator(engines=engines).apply_url("dsn", (ONE,))  # type: ignore[arg-type]

    assert engines.connection.statements == []


async def test_a_lock_waited_out_names_its_holders() -> None:
    engines = FakeEngines(
        FakeResult(),
        _database_error(PostgresMigrator.LOCK_NOT_AVAILABLE),
        FakeResult([4711]),  # type: ignore[list-item]
    )

    with pytest.raises(MigrationLockTimeout, match="4711"):
        await PostgresMigrator(engines=engines).apply_url("dsn", (ONE,))  # type: ignore[arg-type]


async def test_any_other_failure_to_lock_is_itself() -> None:
    failure = _database_error("42501")
    engines = FakeEngines(FakeResult(), failure)

    with pytest.raises(DBAPIError) as raised:
        await PostgresMigrator(engines=engines).apply_url("dsn", (ONE,))  # type: ignore[arg-type]

    assert raised.value is failure


async def test_may_migrate_is_the_databases_answer() -> None:
    engines = FakeEngines(FakeResult(scalar=True), FakeResult(scalar=None))
    migrator = PostgresMigrator(engines=engines)  # type: ignore[arg-type]

    async with migrator.connected("dsn") as conn:
        assert await migrator.may_migrate(conn)
        assert not await migrator.may_migrate(conn)


async def test_pending_reads_what_is_applied_without_the_lock() -> None:
    engines = FakeEngines(
        FakeResult(scalar=False),
        FakeResult(scalar=True),
        _applied(("0001_a", "a")),
        FakeResult(scalar=True),
        _applied(("0001_a", "changed")),
    )
    migrator = PostgresMigrator(engines=engines)  # type: ignore[arg-type]

    async with migrator.connected("dsn") as conn:
        assert await migrator.pending(conn, (ONE, TWO)) == ("0001_a", "0002_b")
        assert await migrator.pending(conn, (ONE, TWO)) == ("0002_b",)
        with pytest.raises(MigrationChecksumError):
            await migrator.pending(conn, (ONE,))
