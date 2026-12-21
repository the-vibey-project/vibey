# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.models.database_endpoints import DatabaseEndpoints
    from vibey.infrastructure.engine.models.migration import Migration
    from vibey.infrastructure.engine.models.migration_report import MigrationReport


@runtime_checkable
class OwnerMigrationInterface(Protocol):
    """`vibey migrate`."""

    async def run(
        self, *, owner_url: str, app: DatabaseEndpoints | None, migrations: tuple[Migration, ...]
    ) -> MigrationReport:
        """Migrate as the owner, reconcile the application role, inspect the guard."""
        ...
