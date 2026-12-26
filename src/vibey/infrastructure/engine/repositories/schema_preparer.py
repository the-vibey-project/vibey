# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Bringing a database to the migrated, guarded state, with the right role for each step.

`SchemaPreparer` is what `build_app()` runs on every start, on the application's own
connection, and it never touches the owner's DSN -- only `vibey migrate` does, so no
process that runs engine sessions or gate commands holds it (review of #1100):

- **A single-DSN install** (the application role may migrate: a superuser or the
  schema's owner) migrates, by the application's URL. The guard is not in force, and the returned status
  says why -- `vibey worker` reports it at every start and `vibey doctor` fails on it.
- **A split install** migrates nothing: `vibey migrate` (the Helm chart's init
  container) already did. It verifies, and refuses to start on a stale schema.

`OwnerMigration` is `vibey migrate`: the owner's DSN, then the reconcile, then the
guard inspected from the application's side. Declared by
`interfaces/database_setup_interface.py` (ADR-0016).
"""

from collections.abc import Awaitable, Callable

import asyncpg

from vibey.infrastructure.engine.models.database_endpoints import DatabaseEndpoints
from vibey.infrastructure.engine.models.migration import Migration
from vibey.infrastructure.engine.models.schema_not_migrated import SchemaNotMigrated
from vibey.infrastructure.engine.repositories.interfaces.schema_preparer_interface import (
    SchemaPreparerInterface,
)
from vibey.infrastructure.engine.repositories.ledger_guard_status import LedgerGuardStatus
from vibey.infrastructure.engine.repositories.migrator import OwnedConnection
from vibey.infrastructure.engine.services.interfaces.ledger_guard_inspector_interface import (
    LedgerGuardInspectorInterface,
)
from vibey.infrastructure.engine.services.interfaces.migrator_interface import MigratorInterface

type Connector = Callable[[str], Awaitable[asyncpg.Connection]]


class SchemaPreparer(SchemaPreparerInterface):
    """Migrates (single-DSN install) or verifies, and reports the guard, on every start."""

    def __init__(
        self,
        *,
        migrator: MigratorInterface,
        inspector: LedgerGuardInspectorInterface,
    ) -> None:
        self._migrator = migrator
        self._inspector = inspector

    async def prepare(
        self,
        app: OwnedConnection,
        endpoints: DatabaseEndpoints,
        migrations: tuple[Migration, ...],
    ) -> LedgerGuardStatus:
        if await self._migrator.may_migrate(app):
            await self._migrator.apply_url(endpoints.app_url, migrations)
        else:
            pending = await self._migrator.pending(app, migrations)
            if pending:
                raise SchemaNotMigrated(pending)
        status: LedgerGuardStatus = await self._inspector.inspect(app)
        return status
