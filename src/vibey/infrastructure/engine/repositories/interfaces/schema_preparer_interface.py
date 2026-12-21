# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `SchemaPreparer` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.models.database_endpoints import DatabaseEndpoints
    from vibey.infrastructure.engine.models.migration import Migration
    from vibey.infrastructure.engine.repositories.interfaces.ledger_guard_status_interface import (
        LedgerGuardStatusInterface,
    )
    from vibey.infrastructure.engine.repositories.interfaces.migrator_interface import (
        MigratorInterface,
    )


@runtime_checkable
class SchemaPreparerInterface(Protocol):
    async def prepare(
        self,
        app: MigratorInterface,
        endpoints: DatabaseEndpoints,
        migrations: tuple[Migration, ...],
    ) -> LedgerGuardStatusInterface: ...
