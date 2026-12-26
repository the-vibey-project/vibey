# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import asyncio
import hashlib
import math
from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from typing import Any, Final, cast

from sqlalchemy import (
    BigInteger,
    Integer,
    Select,
    case,
    column,
    func,
    insert,
    literal,
    or_,
    select,
    table,
)
from sqlalchemy import cast as sql_cast
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncConnection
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
from vibey.infrastructure.engine.models.schema_migration_orm import SchemaMigrationOrm
from vibey.infrastructure.engine.repositories.interfaces.postgres_migrator_interface import (
    PostgresMigratorInterface,
)
from vibey.infrastructure.engine.services.interfaces.migrator_interface import Connector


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

    LOCK_NOT_AVAILABLE: Final = "55P03"
    """The SQLSTATE of a lock wait that ran past lock_timeout."""

    _MIGRATIONS: Final = SchemaMigrationOrm.__table__  # type: ignore[attr-defined]
    _PG_LOCKS: Final = table(
        "pg_locks",
        column("pid"),
        column("locktype"),
        column("database"),
        column("objsubid"),
        column("granted"),
        column("classid"),
        column("objid"),
    )
    _PG_DATABASE: Final = table("pg_database", column("oid"), column("datname"))
    _PG_ROLES: Final = table("pg_roles", column("rolname"), column("rolsuper"))
    _PG_CLASS: Final = table("pg_class", column("oid"), column("relowner"))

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

    @asynccontextmanager
    async def connected(
        self, dsn: str, *, connect: Connector | None = None
    ) -> AsyncIterator[AsyncConnection]:
        """A connection on its own unpooled engine, closed and disposed on the way out.

        `connect` opens the driver connection in the engine's place, for a caller whose
        credentials the URL alone cannot carry (`vibey migrate`'s password file)."""
        options: dict[str, Any] = {"poolclass": NullPool}
        if connect is not None:
            options["async_creator"] = lambda: connect(dsn)
        engine = self._engines.create(dsn, **options)
        try:
            async with engine.connect() as conn:
                yield conn
        finally:
            await engine.dispose()

    async def apply_url(
        self,
        dsn: str,
        migrations: tuple[Migration, ...],
        *,
        check_only: bool = False,
        connect: Connector | None = None,
    ) -> tuple[str, ...]:
        """`apply` on a connection opened for this one run and closed after it."""
        async with self.connected(dsn, connect=connect) as conn:
            return await self.apply(conn, migrations, check_only=check_only)

    async def apply(
        self,
        conn: AsyncConnection,
        migrations: tuple[Migration, ...],
        *,
        check_only: bool = False,
    ) -> tuple[str, ...]:
        """Applies pending migrations in order, each in its own transaction,
        all under the migration lock. Raises MigrationChecksumError if an
        already-applied migration's file has changed, and MigrationLockTimeout
        if another process held the lock past the configured wait. Returns the
        versions applied this call (empty in check_only mode)."""
        if conn.in_transaction():
            raise MigrationInsideTransaction()
        await self._acquire(conn)
        try:
            return await self._apply_locked(conn, migrations, check_only=check_only)
        finally:
            # Released on the way out whatever happened, so a failed migration
            # cannot wedge every later start. A connection that died mid-run
            # took the lock with it: Postgres drops a session's locks when the
            # session ends, and a pool reset unlocks all of them too.
            async with conn.begin():
                await conn.execute(select(func.pg_advisory_unlock(self._lock_key())))

    async def may_migrate(self, conn: AsyncConnection) -> bool:
        """Whether `conn`'s role may apply migrations: a superuser, a member of the role
        that owns `schema_migration`, or -- on a database never migrated -- a role that
        may create in `public`. The application role of a split install is none of
        these (ADR-0055), even on PostgreSQL 14, where `public` still grants CREATE to
        every role by default."""
        migrated = func.to_regclass("schema_migration")
        owner = (
            select(self._PG_CLASS.c.relowner)
            .where(self._PG_CLASS.c.oid == migrated)
            .scalar_subquery()
        )
        statement = select(
            or_(
                self._PG_ROLES.c.rolsuper,
                case(
                    (migrated.is_(None), func.has_schema_privilege("public", "CREATE")),
                    else_=func.pg_has_role(func.current_user(), owner, "MEMBER"),
                ),
            )
        ).where(self._PG_ROLES.c.rolname == func.current_user())
        return bool(await conn.scalar(statement))

    async def pending(
        self, conn: AsyncConnection, migrations: tuple[Migration, ...]
    ) -> tuple[str, ...]:
        """The versions not yet applied, read without DDL and without the lock, so a
        role that may not migrate can still tell a migrated schema from a stale one.
        An applied migration whose file has changed raises MigrationChecksumError, as
        `apply` does."""
        applied: dict[str, str] = {}
        if await conn.scalar(select(func.to_regclass("schema_migration").is_not(None))):
            applied = await self._applied(conn)
        pending: list[str] = []
        for migration in migrations:
            checksum = applied.get(migration.version)
            if checksum is None:
                pending.append(migration.version)
            elif checksum != migration.checksum:
                raise MigrationChecksumError(migration.version)
        return tuple(pending)

    def _lock_key(self) -> Any:
        """The key bound as bigint: a bare int binds as INTEGER, and it is 64 bits."""
        return literal(self.LOCK_KEY, BigInteger())

    def _holders(self) -> Select[Any]:
        """The backends holding the migration lock. A bigint advisory lock is split
        across `classid` (the high half) and `objid` (the low), with `objsubid` 1."""
        locks = self._PG_LOCKS.c
        database = (
            select(self._PG_DATABASE.c.oid)
            .where(self._PG_DATABASE.c.datname == func.current_database())
            .scalar_subquery()
        )
        key = (
            sql_cast(locks.classid, BigInteger)
            .op("<<")(literal(32, Integer()))
            .op("|")(sql_cast(locks.objid, BigInteger))
        )
        return (
            select(locks.pid)
            .where(
                locks.locktype == "advisory",
                locks.database == database,
                locks.objsubid == 1,
                locks.granted.is_(True),
                key == self._lock_key(),
            )
            .order_by(locks.pid)
        )

    async def _applied(self, conn: AsyncConnection) -> dict[str, str]:
        statement = select(self._MIGRATIONS.c["version"], self._MIGRATIONS.c["checksum"])
        return {row.version: row.checksum for row in await conn.execute(statement)}

    async def _run_script(self, conn: AsyncConnection, sql: str) -> None:
        """Run a multi-statement script on the driver connection, inside `conn`'s own
        transaction. SQLAlchemy's asyncpg dialect prepares every statement it executes,
        and PostgreSQL refuses to prepare more than one command, so only the driver's
        simple-query protocol can run a migration file."""
        raw = await conn.get_raw_connection()
        driver = cast(Any, raw.driver_connection)
        await driver.execute(sql)

    async def _acquire(self, conn: AsyncConnection) -> None:
        # Gathered, not awaited in a `try`: an error leaving SQLAlchemy's greenlet
        # silences line tracing until the frame is next resumed, so the handling
        # below would read as never run to the coverage gate.
        (failure,) = await asyncio.gather(self._lock(conn), return_exceptions=True)
        if isinstance(failure, BaseException):
            await self._refuse(conn, failure)

    async def _lock(self, conn: AsyncConnection) -> None:
        async with conn.begin():
            # is_local: the bound applies to this one statement and is gone
            # at COMMIT, so the migrations never run under it. The advisory
            # lock is session-level, so it outlives the transaction.
            await conn.execute(
                select(func.set_config("lock_timeout", f"{self._lock_timeout_ms}ms", True))
            )
            await conn.execute(select(func.pg_advisory_lock(self._lock_key())))

    async def _refuse(self, conn: AsyncConnection, failure: BaseException) -> None:
        """Raise what a failed wait for the lock means: a timeout names its holders,
        anything else is itself."""
        from vibey.infrastructure.engine.models.migration_lock_timeout import MigrationLockTimeout

        waited_out = (
            isinstance(failure, DBAPIError)
            and getattr(failure.orig, "sqlstate", None) == self.LOCK_NOT_AVAILABLE
        )
        if not waited_out:
            raise failure
        async with conn.begin():
            holders = (await conn.execute(self._holders())).scalars().all()
        raise MigrationLockTimeout(
            self.LOCK_KEY, self._lock_timeout_seconds, tuple(holders)
        ) from failure

    async def _apply_locked(
        self,
        conn: AsyncConnection,
        migrations: tuple[Migration, ...],
        *,
        check_only: bool,
    ) -> tuple[str, ...]:
        # Inside the lock too: two sessions racing CREATE TABLE IF NOT EXISTS on
        # a fresh database can still collide on the catalog's unique index. Outside
        # any transaction: the statement is idempotent.
        from vibey.infrastructure.engine.repositories.migrator import Migrator

        await self._run_script(conn, Migrator._ENSURE_SCHEMA_MIGRATION_TABLE)

        async with conn.begin():
            applied = await self._applied(conn)

        newly_applied = []
        for migration in migrations:
            if migration.version in applied:
                if applied[migration.version] != migration.checksum:
                    raise MigrationChecksumError(migration.version)
                continue

            if check_only:
                continue

            async with conn.begin():
                # The insert first: it opens the transaction on the driver connection,
                # so the file and its bookkeeping row commit together or not at all.
                await conn.execute(
                    insert(self._MIGRATIONS).values(
                        version=migration.version, checksum=migration.checksum
                    )
                )
                await self._run_script(conn, migration.sql)
            newly_applied.append(migration.version)

        return tuple(newly_applied)
