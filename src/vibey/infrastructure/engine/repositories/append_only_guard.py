# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Refusing, at the ORM seam, to rewrite the ledger.

The database already turns an UPDATE or DELETE of `event` into nothing, which reads as
success. This raises before the statement leaves the process; the database rules stay as
the backstop for anything that bypasses the seam.
"""

from typing import Final

from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncEngine
from sqlalchemy.sql.dml import Delete, Update

from vibey.infrastructure.engine.models.append_only_violation import AppendOnlyViolation
from vibey.infrastructure.engine.repositories.interfaces.append_only_guard_interface import (
    AppendOnlyGuardInterface,
)


class AppendOnlyGuard(AppendOnlyGuardInterface):
    TABLES: Final = frozenset({"event"})

    def __init__(self, tables: frozenset[str] = TABLES) -> None:
        self._tables = tables

    def install(self, engine: AsyncEngine) -> None:
        # Core statements and the ORM's flush both pass `before_execute`.
        if not event.contains(engine.sync_engine, "before_execute", self._refuse):
            event.listen(engine.sync_engine, "before_execute", self._refuse)

    def _refuse(
        self,
        conn: object,
        clauseelement: object,
        multiparams: object,
        params: object,
        execution_options: object,
    ) -> None:
        if isinstance(clauseelement, (Update, Delete)):
            table = getattr(clauseelement.table, "name", None)
            if table in self._tables:
                raise AppendOnlyViolation(str(table))
