# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import hashlib
from pathlib import Path

import asyncpg

from vibey.infrastructure.engine.models.migration import Migration
from vibey.infrastructure.engine.repositories.interfaces.migrator_interface import MigratorInterface

type OwnedConnection = asyncpg.pool.PoolConnectionProxy | asyncpg.Connection


class Migrator(MigratorInterface):
    """Forward-only SQL migrations, applied in lexical order and tracked in
    schema_migration(version, applied_at, checksum).

    They run as the schema's owner (ADR-0055): `vibey migrate`, or `build_app()` on every
    start when it holds the owner's DSN (`VIBEY_PG_MIGRATE_URL`) or its own role may
    migrate; otherwise `build_app()` only verifies, with `pending`. Every run also
    re-verifies the checksum of each applied migration: an
    edited, already-applied migration is a bug, not a convenience, and it fails the
    start with `MigrationChecksumError`.

    Runs are serialized. Pods that start together (a KEDA scale-out, a Helm
    rollout) would otherwise each read the same applied set and race to apply the
    same pending migration. `PostgresMigrator.apply` holds a session-level Postgres
    advisory lock from before it creates `schema_migration` until the last pending
    migration has committed, so one process migrates and the rest wait, then find
    nothing left to do. The wait is bounded, so a wedged holder fails its waiters
    loudly, naming its backend pid, instead of hanging them.
    """

    @staticmethod
    def _checksum(sql: str) -> str:
        return hashlib.sha256(sql.encode()).hexdigest()

    @staticmethod
    def discover_migrations(directory: Path) -> tuple[Migration, ...]:
        migrations = []
        for path in sorted(directory.glob("*.sql")):
            sql = path.read_text()
            migrations.append(
                Migration(version=path.stem, path=path, sql=sql, checksum=Migrator._checksum(sql))
            )
        return tuple(migrations)

    _ENSURE_SCHEMA_MIGRATION_TABLE = """
CREATE TABLE IF NOT EXISTS schema_migration (
    version     text PRIMARY KEY,
    applied_at  timestamptz NOT NULL DEFAULT now(),
    checksum    text NOT NULL
);
"""

    _LOCK_HOLDERS = """
SELECT pid
FROM pg_locks
WHERE locktype = 'advisory'
  AND database = (SELECT oid FROM pg_database WHERE datname = current_database())
  AND objsubid = 1
  AND granted
  AND ((classid::bigint << 32) | objid::bigint) = $1
ORDER BY pid
"""

    _MAY_MIGRATE = """
SELECT r.rolsuper
    OR CASE
           WHEN to_regclass('schema_migration') IS NULL
               THEN has_schema_privilege('public', 'CREATE')
           ELSE pg_has_role(
               current_user,
               (SELECT relowner FROM pg_class WHERE oid = to_regclass('schema_migration')),
               'MEMBER'
           )
       END
FROM pg_roles r
WHERE r.rolname = current_user
"""

    @staticmethod
    async def apply_migrations(
        conn: OwnedConnection,
        migrations: tuple[Migration, ...],
        *,
        check_only: bool = False,
    ) -> tuple[str, ...]:
        """`PostgresMigrator().apply` with the default wait.

        A module-level function because it is this module's public façade (the
        exception ADR-0016 names): the test harness migrates its template database
        through it, as do the contract and repository fixtures, and it predates the
        class. New callers that need a configured wait take a `PostgresMigrator`.
        """
        from vibey.infrastructure.engine.repositories.postgres_migrator import PostgresMigrator

        return await PostgresMigrator().apply(conn, migrations, check_only=check_only)
