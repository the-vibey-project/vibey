# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The fleet ledger project: where measurements no one project owns are appended (#646).

The ledger is per project (`event.project_id` is NOT NULL, `seq` is gapless per project), so
those measurements need a project row of their own. It is ensured at first use, dated at the
Unix epoch and in the terminal phase, and "the latest project" skips it by its repo path."""

from datetime import UTC, datetime
from typing import Final
from uuid import UUID

from sqlalchemy.dialects.postgresql import insert as pg_insert

from vibey.domain.engine.models.phase import Phase
from vibey.infrastructure.engine.repositories.interfaces.fleet_ledger_project_interface import (
    FleetLedgerProjectInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_orm_interface import (
    PostgresOrmInterface,
)
from vibey.infrastructure.engine.repositories.orm_tables import OrmTables


class FleetLedgerProject(FleetLedgerProjectInterface):
    REPO_PATH_PREFIX: Final = "vibey-fleet:"
    """No checkout path starts with this: a real one is absolute."""

    NAME: Final = "vibey fleet measurements"
    CREATED_AT: Final = datetime(1970, 1, 1, tzinfo=UTC)

    def __init__(self, orm: PostgresOrmInterface, *, project_id: UUID) -> None:
        self._orm = orm
        self._project_id = project_id
        self._projects = OrmTables().table("project")
        self._ensured = False

    @property
    def project_id(self) -> UUID:
        return self._project_id

    async def ensure(self) -> UUID:
        if self._ensured:
            return self._project_id
        statement = (
            pg_insert(self._projects)
            .values(
                id=self._project_id,
                name=self.NAME,
                repo_path=f"{self.REPO_PATH_PREFIX}{self._project_id}",
                phase=Phase.DONE.value,
                cycle=1,
                max_cycles=10,
                config={"fleet": True, "holds": "measurements no one project owns (8.g)"},
                created_at=self.CREATED_AT,
                updated_at=self.CREATED_AT,
            )
            .on_conflict_do_nothing(index_elements=[self._projects.c["id"]])
        )
        async with self._orm.transaction() as connection:
            await connection.execute(statement)
        # Remembered only after the commit, so a failed insert is tried again.
        self._ensured = True
        return self._project_id
