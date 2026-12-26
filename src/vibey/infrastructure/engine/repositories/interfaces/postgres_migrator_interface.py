# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `PostgresMigrator` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from contextlib import AbstractAsyncContextManager
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.models.migration import Migration
    from vibey.infrastructure.engine.services.interfaces.migrator_interface import Connector


@runtime_checkable
class PostgresMigratorInterface(Protocol):
    @classmethod
    def from_environ(cls, environ: Mapping[str, str]) -> PostgresMigratorInterface:
        """The migrator `build_app()` wires: the wait comes from VIBEY_MIGRATION_LOCK_TIMEOUT_SECONDS, and unset or blank means the default. A value that is not a usable number of seconds fails here rather than falling back -- a silent default is how a misconfiguration hides until the day it matters."""
        ...

    @property
    def lock_timeout_seconds(self) -> float: ...

    def connected(
        self, dsn: str, *, connect: Connector | None = ...
    ) -> AbstractAsyncContextManager[Any]:
        """A connection of the migrator's own to `dsn`, closed on the way out."""
        ...

    async def apply_url(
        self,
        dsn: str,
        migrations: tuple[Migration, ...],
        *,
        check_only: bool = ...,
        connect: Connector | None = ...,
    ) -> tuple[str, ...]:
        """`apply` on a connection opened from `dsn` for this one run."""
        ...

    async def apply(
        self, conn: Any, migrations: tuple[Migration, ...], *, check_only: bool = ...
    ) -> tuple[str, ...]:
        """Applies pending migrations in order, each in its own transaction, all under the migration lock. Raises MigrationChecksumError if an already-applied migration's file has changed, and MigrationLockTimeout if another process held the lock past the configured wait. Returns the versions applied this call (empty in check_only mode)."""
        ...

    async def may_migrate(self, conn: Any) -> bool:
        """Whether `conn`'s role may apply migrations: a superuser, a member of the role that owns `schema_migration`, or -- on a database never migrated -- a role that may create in `public`. The application role of a split install is none of these (ADR-0055), even on PostgreSQL 14, where `public` still grants CREATE to every role by default."""
        ...

    async def pending(self, conn: Any, migrations: tuple[Migration, ...]) -> tuple[str, ...]:
        """The versions not yet applied, read without DDL and without the lock, so a role that may not migrate can still tell a migrated schema from a stale one. An applied migration whose file has changed raises MigrationChecksumError, as `apply` does."""
        ...
