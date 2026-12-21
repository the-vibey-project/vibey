# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Awaitable, Callable

import asyncpg

from vibey.infrastructure.engine.models.database_endpoints import DatabaseEndpoints
from vibey.infrastructure.engine.models.migration import Migration
from vibey.infrastructure.engine.models.migration_report import MigrationReport
from vibey.infrastructure.engine.repositories.interfaces.owner_migration_interface import (
    OwnerMigrationInterface,
)
from vibey.infrastructure.engine.services.interfaces.database_role_reconciler_interface import (
    DatabaseRoleReconcilerInterface,
)
from vibey.infrastructure.engine.services.interfaces.ledger_guard_inspector_interface import (
    LedgerGuardInspectorInterface,
)
from vibey.infrastructure.engine.services.interfaces.migrator_interface import MigratorInterface

type Connector = Callable[[str], Awaitable[asyncpg.Connection]]


class OwnerMigration(OwnerMigrationInterface):
    """`vibey migrate`: migrate as the owner, reconcile the application role, inspect."""

    def __init__(
        self,
        *,
        migrator: MigratorInterface,
        reconciler: DatabaseRoleReconcilerInterface,
        inspector: LedgerGuardInspectorInterface,
        connect: Connector = asyncpg.connect,
    ) -> None:
        self._migrator = migrator
        self._reconciler = reconciler
        self._inspector = inspector
        self._connect = connect

    async def run(
        self,
        *,
        owner_url: str,
        app: DatabaseEndpoints | None,
        migrations: tuple[Migration, ...],
    ) -> MigrationReport:
        """Migrate with `owner_url`. With `app`, reconcile the role its DSN names --
        unless that is the owner itself, which no grant can guard -- then connect as it
        and inspect the guard. Without `app`, migrate only."""
        owner = await self._connect(owner_url)
        try:
            # Before any migration SQL runs as the owner, nobody else may create in
            # `public` -- where an unqualified name in that SQL would look.
            await self._reconciler.close_schema(owner)
            applied = await self._migrator.apply(owner, migrations)
            if app is None:
                return MigrationReport(applied, None, None)
            owner_role = str(await owner.fetchval("SELECT current_user"))
            role = app.app_role
            reconciled: str | None = None
            if role is not None and role != owner_role:
                await self._reconciler.reconcile(
                    owner, app_role=role, app_password=app.app_password
                )
                reconciled = role
        finally:
            await owner.close()
        connection = await self._connect(app.app_url)
        try:
            guard = await self._inspector.inspect(connection)
        finally:
            await connection.close()
        return MigrationReport(applied, reconciled, guard)
