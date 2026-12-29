# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The database checks of `vibey doctor`, over the family's engine factory."""

from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncConnection
from sqlalchemy.pool import NullPool

from vibey.infrastructure.bootstrap.services.async_engine_factory import AsyncEngineFactory
from vibey.infrastructure.bootstrap.services.interfaces.async_engine_factory_interface import (
    AsyncEngineFactoryInterface,
)
from vibey.infrastructure.engine.models.cluster_check import ClusterCheck
from vibey.infrastructure.engine.repositories.migrator import Migrator
from vibey.infrastructure.engine.repositories.orm_tables import OrmTables
from vibey.infrastructure.engine.services.interfaces.database_check_interface import (
    DatabaseCheckInterface,
)
from vibey.infrastructure.engine.services.interfaces.database_security_checks_interface import (
    DatabaseSecurityChecksInterface,
)
from vibey.infrastructure.engine.services.postgres import Postgres


class DatabaseCheck(DatabaseCheckInterface):
    """Is the database reachable, supported and migrated. One unpooled engine per run."""

    def __init__(self, *, engines: AsyncEngineFactoryInterface | None = None) -> None:
        self._engines = AsyncEngineFactory() if engines is None else engines

    async def run(
        self,
        dsn: str,
        migrations_dir: Path | None,
        *,
        security: DatabaseSecurityChecksInterface | None = None,
    ) -> tuple[ClusterCheck, ...]:
        engine = self._engines.create(dsn, poolclass=NullPool)
        try:
            try:
                conn = await engine.connect()
            except Exception as exc:
                # A preflight reports every failure to connect (refused, unresolvable, bad
                # password, unknown database) as a failed check. SQLAlchemy does not wrap
                # all of the driver's connect errors, and the driver is not imported here.
                return (ClusterCheck("database", False, f"cannot connect: {exc}"),)
            try:
                return await self._checks(conn, dsn, migrations_dir, security)
            finally:
                await conn.close()
        finally:
            await engine.dispose()

    async def _checks(
        self,
        conn: AsyncConnection,
        dsn: str,
        migrations_dir: Path | None,
        security: DatabaseSecurityChecksInterface | None,
    ) -> tuple[ClusterCheck, ...]:
        try:
            raw_version = await conn.scalar(select(func.current_setting("server_version_num")))
        except SQLAlchemyError as exc:
            return (ClusterCheck("database", False, f"version check failed: {exc}"),)
        checks = [self._version(str(raw_version))]
        if migrations_dir is not None:
            checks.append(await self._migrations(conn, migrations_dir))
        if security is not None:
            # The security checks speak to the driver connection, in no transaction of ours;
            # this also clears one a failed read above left aborted.
            await conn.rollback()
            raw = await conn.get_raw_connection()
            checks.extend(await security.run(raw.driver_connection, dsn))
        return tuple(checks)

    def _version(self, raw_version: str) -> ClusterCheck:
        version = Postgres.parse_postgres_server_version(raw_version)
        if version is None:
            return ClusterCheck(
                "database", False, "server returned an unreadable PostgreSQL version"
            )
        if not version.supported:
            return ClusterCheck(
                "database",
                False,
                f"PostgreSQL {version} is below vibey's {Postgres.POSTGRES_MIN_MAJOR}+ support floor",
            )
        return ClusterCheck("database", True, f"PostgreSQL {version}; connected")

    async def _migrations(self, conn: AsyncConnection, migrations_dir: Path) -> ClusterCheck:
        """The worker applies migrations at startup, so a pending migration here means startup
        did not finish or the image is older than the database expects."""
        expected = {m.version for m in Migrator.discover_migrations(migrations_dir)}
        if not expected:
            return ClusterCheck("migrations", False, f"no migrations found at {migrations_dir}")
        table = OrmTables().table("schema_migration")
        try:
            rows = (await conn.execute(select(table.c["version"]))).scalars().all()
        except SQLAlchemyError as exc:
            return ClusterCheck("migrations", False, f"schema_migration unreadable: {exc}")
        applied = {str(version) for version in rows}
        pending = sorted(expected - applied)
        if pending:
            return ClusterCheck(
                "migrations", False, f"pending: {', '.join(pending)}; run `vibey migrate`"
            )
        return ClusterCheck("migrations", True, f"{len(applied)} applied")
