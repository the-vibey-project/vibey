# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The database checks of `vibey doctor --cluster`, over the family's engine factory (#769).

The two tests against a real database are in `db/test_database_check_integration.py`."""

from pathlib import Path

from sqlalchemy.exc import ProgrammingError
from sqlalchemy.pool import NullPool

from tests.fakes.database_engines import InMemoryDatabaseEngines
from vibey.bootstrap.engine.services.bootstrap_support import BootstrapSupport
from vibey.infrastructure.engine.models.cluster_check import ClusterCheck
from vibey.infrastructure.engine.repositories.migrator import Migrator
from vibey.infrastructure.engine.services.database_check import DatabaseCheck
from vibey.infrastructure.engine.services.interfaces.database_check_interface import (
    DatabaseCheckInterface,
)

_DSN = "postgresql://probe@db.ns.svc.cluster.local:5432/vibey"
_DEAD_DSN = "postgresql://nobody@127.0.0.1:1/nothing"


def _boom() -> ProgrammingError:
    return ProgrammingError("stmt", {}, Exception("boom"))


def _versions() -> set[str]:
    return {m.version for m in Migrator.discover_migrations(BootstrapSupport.migrations_dir())}


async def _run(
    server: InMemoryDatabaseEngines, migrations: Path | None = None
) -> dict[str, ClusterCheck]:
    checks = await DatabaseCheck(engines=server).run(
        _DSN, migrations or BootstrapSupport.migrations_dir()
    )
    return {c.name: c for c in checks}


async def test_a_connected_and_migrated_database_passes_both() -> None:
    server = InMemoryDatabaseEngines(applied=_versions())
    found = await _run(server)
    assert list(found) == ["database", "migrations"]
    assert all(c.ok for c in found.values())
    assert found["database"].detail == "PostgreSQL 17.2; connected"
    assert found["migrations"].detail == f"{len(_versions())} applied"
    assert server.connections[0].closed and server.engines[0].disposed


async def test_an_unreachable_host_cannot_connect() -> None:
    (check,) = await DatabaseCheck().run(_DEAD_DSN, BootstrapSupport.migrations_dir())
    assert check.name == "database" and not check.ok
    assert check.detail.startswith("cannot connect: ")


async def test_a_refused_connection_disposes_the_engine() -> None:
    server = InMemoryDatabaseEngines(reachable=False)
    found = await _run(server)
    assert found["database"].detail == "cannot connect: connection refused"
    assert list(found) == ["database"] and server.engines[0].disposed


async def test_an_unsupported_server_is_below_the_floor_and_still_checks_migrations() -> None:
    found = await _run(InMemoryDatabaseEngines(server_version_num="130023", applied=_versions()))
    assert not found["database"].ok and "below" in found["database"].detail
    assert found["migrations"].ok


async def test_an_unreadable_version_is_reported_and_still_checks_migrations() -> None:
    found = await _run(InMemoryDatabaseEngines(server_version_num="unknown"))
    assert not found["database"].ok and "unreadable" in found["database"].detail
    assert "migrations" in found


async def test_a_failed_version_query_reports_only_the_database_and_cleans_up() -> None:
    server = InMemoryDatabaseEngines(version_error=_boom())
    found = await _run(server)
    assert list(found) == ["database"]
    assert found["database"].detail.startswith("version check failed: ")
    assert server.connections[0].closed and server.engines[0].disposed


async def test_the_engine_is_unpooled() -> None:
    server = InMemoryDatabaseEngines()
    await _run(server)
    assert server.asked == [(_DSN, {"poolclass": NullPool})]


async def test_migrations_without_any_files_fail(tmp_path: Path) -> None:
    found = await _run(InMemoryDatabaseEngines(), tmp_path)
    assert not found["migrations"].ok and "no migrations found" in found["migrations"].detail


async def test_a_pending_version_is_named(tmp_path: Path) -> None:
    (tmp_path / "9999_from_a_newer_image.sql").write_text("SELECT 1;")
    found = await _run(InMemoryDatabaseEngines(), tmp_path)
    assert found["migrations"].detail == "pending: 9999_from_a_newer_image; run `vibey migrate`"


async def test_an_unreadable_schema_migration_fails() -> None:
    found = await _run(InMemoryDatabaseEngines(migrations_error=_boom()))
    assert not found["migrations"].ok and "unreadable" in found["migrations"].detail


class _Security:
    def __init__(self) -> None:
        self.seen: list[tuple[object, str]] = []

    async def run(self, conn: object, dsn: str) -> tuple[ClusterCheck, ...]:
        self.seen.append((conn, dsn))
        return (ClusterCheck("ledger-guard", True, "in force"),)


async def test_the_security_checks_get_the_driver_connection_outside_any_transaction() -> None:
    server, security = InMemoryDatabaseEngines(migrations_error=_boom()), _Security()
    checks = await DatabaseCheck(engines=server).run(_DSN, None, security=security)
    assert [c.name for c in checks] == ["database", "ledger-guard"]
    connection = server.connections[0]
    assert security.seen == [(connection.driver, _DSN)] and connection.rollbacks == 1


def test_the_check_is_its_declared_seam() -> None:
    assert isinstance(DatabaseCheck(), DatabaseCheckInterface)
