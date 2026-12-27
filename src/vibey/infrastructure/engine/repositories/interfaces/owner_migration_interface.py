# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `OwnerMigration` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.models.database_endpoints import DatabaseEndpoints
    from vibey.infrastructure.engine.models.migration import Migration
    from vibey.infrastructure.engine.models.migration_report import MigrationReport


@runtime_checkable
class OwnerMigrationInterface(Protocol):
    async def run(
        self, *, owner_url: str, app: DatabaseEndpoints | None, migrations: tuple[Migration, ...]
    ) -> MigrationReport:
        """Migrate with `owner_url`. With `app`, reconcile the role its DSN names -- unless that is the owner itself, which no grant can guard -- then connect as it and inspect the guard. Without `app`, migrate only."""
        ...
