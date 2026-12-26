# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import hashlib
import math
from collections.abc import Mapping
from typing import Final

import asyncpg
from sqlalchemy.pool import NullPool

from vibey.infrastructure.bootstrap.services.async_engine_factory import AsyncEngineFactory
from vibey.infrastructure.bootstrap.services.interfaces.async_engine_factory_interface import (
    AsyncEngineFactoryInterface,
)
from vibey.infrastructure.engine.models.migration import Migration
from vibey.infrastructure.engine.models.migration_checksum_error import MigrationChecksumError
from vibey.infrastructure.engine.models.migration_inside_transaction import (
    MigrationInsideTransaction,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_migrator_interface import (
    PostgresMigratorInterface,
)

type OwnedConnection = asyncpg.pool.PoolConnectionProxy | asyncpg.Connection


class PostgresMigrator(PostgresMigratorInterface):
    """Applies pending migrations under the migration advisory lock.

    Blocking here is deliberate, and it is not the wait ADR-0029 forbids. That
    rule governs a worker holding a job, which defers on contention because it
    has other work it can do. `apply` runs inside `build_app()`, before anything
    has been claimed, and a process that cannot see a migrated schema has
    nothing else it could do; the alternative to waiting is exiting and being
    restarted to wait again. The bound keeps the wait honest.
    """

    LOCK_NAMESPACE: Final = "vibey.migrate"
    LOCK_KEY: Final = int.from_bytes(
        hashlib.sha256(LOCK_NAMESPACE.encode()).digest()[:8], "big", signed=True
    )
    """ADR-0029's derivation -- the first eight bytes of a namespaced sha256 as
    a signed bigint -- so it cannot collide with the integrate lock or any
    other advisory-lock use in the database.

    A class constant rather than a setting, and deliberately so. ADR-0018 wants
    a key wherever a value could be one, but this value is the contract between
    every process that migrates one database, the old and new releases of a
    rolling upgrade included: two processes configured with different keys
    would not exclude each other at all, and nothing would say so. Separate
    deployments need no key of their own either, because advisory locks are
    scoped to one database. It must never change between releases."""

    LOCK_TIMEOUT_ENV: Final = "VIBEY_MIGRATION_LOCK_TIMEOUT_SECONDS"
    DEFAULT_LOCK_TIMEOUT_SECONDS: Final = 300.0
    """Five minutes: longer than any migration this tree ships takes to apply,
    short enough that a wedged holder surfaces as a failed start rather than a
    pod that looks healthy and never arrives."""

    MAX_LOCK_TIMEOUT_MS: Final = 2_147_483_647
    """Postgres's own ceiling on lock_timeout (INT_MAX milliseconds)."""

    def __init__(
        self,
        *,
        lock_timeout_seconds: float = DEFAULT_LOCK_TIMEOUT_SECONDS,
        engines: AsyncEngineFactoryInterface | None = None,
    ) -> None:
        """`lock_timeout_seconds` bounds the wait for another process's
        migration; 0 waits indefinitely, which is Postgres's own meaning for
        lock_timeout = 0."""
        from vibey.infrastructure.engine.models.invalid_migration_lock_timeout import (
            InvalidMigrationLockTimeout,
        )

        if not (
            math.isfinite(lock_timeout_seconds)
            and lock_timeout_seconds >= 0
            and math.ceil(lock_timeout_seconds * 1000) <= self.MAX_LOCK_TIMEOUT_MS
        ):
            raise InvalidMigrationLockTimeout(repr(lock_timeout_seconds))
        self._engines = AsyncEngineFactory() if engines is None else engines
        self._lock_timeout_seconds = lock_timeout_seconds
        # Rounded up: a positive wait must never collapse to 0ms, which Postgres
        # reads as "wait forever" -- the opposite of what was asked for.
        self._lock_timeout_ms = math.ceil(lock_timeout_seconds * 1000)

    @classmethod
    def from_environ(cls, environ: Mapping[str, str]) -> "PostgresMigrator":
        """The migrator `build_app()` wires: the wait comes from
        VIBEY_MIGRATION_LOCK_TIMEOUT_SECONDS, and unset or blank means the
        default. A value that is not a usable number of seconds fails here
        rather than falling back -- a silent default is how a misconfiguration
        hides until the day it matters."""
        from vibey.infrastructure.engine.models.invalid_migration_lock_timeout import (
            InvalidMigrationLockTimeout,
        )

        raw = environ.get(cls.LOCK_TIMEOUT_ENV, "").strip()
        if not raw:
            return cls()
        try:
            seconds = float(raw)
        except ValueError:
            raise InvalidMigrationLockTimeout(raw) from None
        return cls(lock_timeout_seconds=seconds)

    @property
    def lock_timeout_seconds(self) -> float:
        return self._lock_timeout_seconds

    async def apply_url(
        self, dsn: str, migrations: tuple[Migration, ...], *, check_only: bool = False
    ) -> tuple[str, ...]:
        """`apply` on a connection opened for this one run and closed after it."""
        engine = self._engines.create(dsn, poolclass=NullPool)
        try:
            async with engine.connect() as conn:
                # The driver's own connection, until `apply` takes an AsyncConnection (#604).
                raw = await conn.get_raw_connection()
                return await self.apply(raw.driver_connection, migrations, check_only=check_only)
        finally:
            await engine.dispose()

    async def apply(
        self,
        conn: OwnedConnection,
        migrations: tuple[Migration, ...],
        *,
        check_only: bool = False,
    ) -> tuple[str, ...]:
        """Applies pending migrations in order, each in its own transaction,
        all under the migration lock. Raises MigrationChecksumError if an
        already-applied migration's file has changed, and MigrationLockTimeout
        if another process held the lock past the configured wait. Returns the
        versions applied this call (empty in check_only mode)."""
        if conn.is_in_transaction():
            raise MigrationInsideTransaction()
        await self._acquire(conn)
        try:
            return await self._apply_locked(conn, migrations, check_only=check_only)
        finally:
            # Released on the way out whatever happened, so a failed migration
            # cannot wedge every later start. A connection that died mid-run
            # took the lock with it: Postgres drops a session's locks when the
            # session ends, and a pool reset unlocks all of them too.
            await conn.execute("SELECT pg_advisory_unlock($1)", self.LOCK_KEY)

    async def may_migrate(self, conn: OwnedConnection) -> bool:
        """Whether `conn`'s role may apply migrations: a superuser, a member of the role
        that owns `schema_migration`, or -- on a database never migrated -- a role that
        may create in `public`. The application role of a split install is none of
        these (ADR-0055), even on PostgreSQL 14, where `public` still grants CREATE to
        every role by default."""
        from vibey.infrastructure.engine.repositories.migrator import Migrator

        return bool(await conn.fetchval(Migrator._MAY_MIGRATE))

    async def pending(
        self, conn: OwnedConnection, migrations: tuple[Migration, ...]
    ) -> tuple[str, ...]:
        """The versions not yet applied, read without DDL and without the lock, so a
        role that may not migrate can still tell a migrated schema from a stale one.
        An applied migration whose file has changed raises MigrationChecksumError, as
        `apply` does."""
        applied: dict[str, str] = {}
        if await conn.fetchval("SELECT to_regclass('schema_migration') IS NOT NULL"):
            rows = await conn.fetch("SELECT version, checksum FROM schema_migration")
            applied = {row["version"]: row["checksum"] for row in rows}
        pending: list[str] = []
        for migration in migrations:
            checksum = applied.get(migration.version)
            if checksum is None:
                pending.append(migration.version)
            elif checksum != migration.checksum:
                raise MigrationChecksumError(migration.version)
        return tuple(pending)

    async def _acquire(self, conn: OwnedConnection) -> None:
        from vibey.infrastructure.engine.models.migration_lock_timeout import MigrationLockTimeout
        from vibey.infrastructure.engine.repositories.migrator import Migrator

        try:
            async with conn.transaction():
                # is_local: the bound applies to this one statement and is gone
                # at COMMIT, so the migrations never run under it. The advisory
                # lock is session-level, so it outlives the transaction.
                await conn.execute(
                    "SELECT set_config('lock_timeout', $1, true)",
                    f"{self._lock_timeout_ms}ms",
                )
                await conn.execute("SELECT pg_advisory_lock($1)", self.LOCK_KEY)
        except asyncpg.exceptions.LockNotAvailableError as exc:
            holders = await conn.fetch(Migrator._LOCK_HOLDERS, self.LOCK_KEY)
            raise MigrationLockTimeout(
                self.LOCK_KEY,
                self._lock_timeout_seconds,
                tuple(row["pid"] for row in holders),
            ) from exc

    async def _apply_locked(
        self,
        conn: OwnedConnection,
        migrations: tuple[Migration, ...],
        *,
        check_only: bool,
    ) -> tuple[str, ...]:
        # Inside the lock too: two sessions racing CREATE TABLE IF NOT EXISTS on
        # a fresh database can still collide on the catalog's unique index.
        from vibey.infrastructure.engine.repositories.migrator import Migrator

        await conn.execute(Migrator._ENSURE_SCHEMA_MIGRATION_TABLE)

        applied_rows = await conn.fetch("SELECT version, checksum FROM schema_migration")
        applied = {row["version"]: row["checksum"] for row in applied_rows}

        newly_applied = []
        for migration in migrations:
            if migration.version in applied:
                if applied[migration.version] != migration.checksum:
                    raise MigrationChecksumError(migration.version)
                continue

            if check_only:
                continue

            async with conn.transaction():
                await conn.execute(migration.sql)
                await conn.execute(
                    "INSERT INTO schema_migration (version, checksum) VALUES ($1, $2)",
                    migration.version,
                    migration.checksum,
                )
            newly_applied.append(migration.version)

        return tuple(newly_applied)
