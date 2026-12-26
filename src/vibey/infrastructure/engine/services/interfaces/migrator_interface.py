# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract for bringing one database's schema up to date.

Interfaces declare; they never consume. The seam names the connections and the
`Migration` record it is declared over, imported under TYPE_CHECKING so the module
has no runtime dependency on the code that implements it.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from contextlib import AbstractAsyncContextManager
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.models.migration import Migration

type Connector = Callable[[str], Awaitable[Any]]


@runtime_checkable
class MigratorInterface(Protocol):
    """Applies pending migrations, serialized against every other process
    migrating the same database.

    The serialization is part of the contract, not an implementation detail:
    `build_app()` runs this on every start, and replicas start together.
    """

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
        """Apply what is pending on `conn` -- a connection with no open
        transaction -- and return the versions applied by this call (empty in
        `check_only` mode, which verifies checksums and applies nothing)."""
        ...

    async def may_migrate(self, conn: Any) -> bool:
        """Whether `conn`'s role may apply migrations (a superuser, the owner of the
        migration catalog, or a creator on a never-migrated database)."""
        ...

    async def pending(self, conn: Any, migrations: tuple[Migration, ...]) -> tuple[str, ...]:
        """The versions not yet applied, read without DDL or the lock."""
        ...
