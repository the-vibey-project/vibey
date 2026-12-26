# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.sql import Select
from sqlalchemy.sql.dml import ReturningInsert

from vibey.application.engine.contracts.rotation_cursor import RotationCursor
from vibey.domain.engine.models.engine_id import EngineId
from vibey.infrastructure.engine.models.rotation_cursor_row_mapper import (
    RotationCursorRowMapper,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_orm_interface import (
    PostgresOrmInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_rotation_cursor_repository_interface import (
    PostgresRotationCursorRepositoryInterface,
)
from vibey.infrastructure.engine.repositories.orm_tables import OrmTables
from vibey.infrastructure.engine.repositories.rotation_cursor_repository_support import (
    RotationCursorRepositorySupport,
)


class PostgresRotationCursorRepository(PostgresRotationCursorRepositoryInterface):
    def __init__(
        self, orm: PostgresOrmInterface, *, rows: RotationCursorRowMapper | None = None
    ) -> None:
        if rows is None:
            rows = RotationCursorRepositorySupport.cursor_rows()
        self._orm = orm
        self._rows = rows
        self._cursors = OrmTables().table("rotation_cursor")

    @staticmethod
    def _writable(cursor: RotationCursor) -> EngineId:
        """The cursor's engine id, as long as it is one this vibey knows.

        Writers stay strict (vibey#287): this vibey reads a newer engine's cursor but
        never writes one, because it never selects that engine.
        """
        engine_id = cursor.engine_id
        if not isinstance(engine_id, EngineId):
            raise ValueError(
                f"refusing to write the rotation cursor of engine {engine_id.value!r}, "
                "which this vibey does not know"
            )
        return engine_id

    async def get(self, project_id: UUID, engine_id: EngineId) -> RotationCursor | None:
        """Get cursor for one engine, or None if not initialized."""
        cursors = self._cursors
        statement = select(cursors).where(
            cursors.c["project_id"] == project_id, cursors.c["engine_id"] == engine_id.value
        )
        async with self._orm.connect() as conn:
            row = (await conn.execute(statement)).mappings().first()
        return None if row is None else self._rows.to_cursor(dict(row))

    async def list_for_project(self, project_id: UUID) -> tuple[RotationCursor, ...]:
        """Get all cursors for a project, including any a newer vibey keeps for an
        engine this one does not know."""
        async with self._orm.connect() as conn:
            rows = (await conn.execute(self._all_of(project_id))).mappings().all()
        return tuple(self._rows.to_cursor(dict(row)) for row in rows)

    async def upsert(self, cursor: RotationCursor) -> RotationCursor:
        """Insert or update a cursor."""
        statement = self._upsert(cursor, self._writable(cursor))
        async with self._orm.transaction() as conn:
            row = (await conn.execute(statement)).mappings().one()
        return self._rows.to_cursor(dict(row))

    async def update_many(
        self, project_id: UUID, cursors: tuple[RotationCursor, ...]
    ) -> tuple[RotationCursor, ...]:
        """Update multiple cursors atomically (used after SWRR selection).

        This is the critical operation that must happen transactionally with
        job leasing so a crash cannot double-advance the cursor. Every cursor is
        checked before the transaction opens, so a refused one writes none.
        """
        statements = tuple(self._upsert(cursor, self._writable(cursor)) for cursor in cursors)
        async with self._orm.transaction() as conn:
            rows = [(await conn.execute(each)).mappings().one() for each in statements]
        return tuple(self._rows.to_cursor(dict(row)) for row in rows)

    async def initialize_for_project(
        self, project_id: UUID, engines: tuple[EngineId, ...]
    ) -> tuple[RotationCursor, ...]:
        """Initialize cursors for all engines in a project.

        Sets current=0 and order based on engine position in the tuple.
        Idempotent - only inserts if not present. Returns every cursor the
        project has afterwards, including any a newer vibey keeps.
        """
        cursors = self._cursors
        async with self._orm.transaction() as conn:
            for idx, engine_id in enumerate(engines):
                await conn.execute(
                    pg_insert(cursors)
                    .values(project_id=project_id, engine_id=engine_id.value, current=0, order=idx)
                    .on_conflict_do_nothing(
                        index_elements=[cursors.c["project_id"], cursors.c["engine_id"]]
                    )
                )
            rows = (await conn.execute(self._all_of(project_id))).mappings().all()
        return tuple(self._rows.to_cursor(dict(row)) for row in rows)

    def _all_of(self, project_id: UUID) -> Select[Any]:
        cursors = self._cursors
        return (
            select(cursors)
            .where(cursors.c["project_id"] == project_id)
            .order_by(cursors.c["order"])
        )

    def _upsert(self, cursor: RotationCursor, engine_id: EngineId) -> ReturningInsert[Any]:
        """The one statement both writers use."""
        cursors = self._cursors
        insert = pg_insert(cursors).values(
            project_id=cursor.project_id,
            engine_id=engine_id.value,
            current=cursor.current,
            order=cursor.order,
        )
        return insert.on_conflict_do_update(
            index_elements=[cursors.c["project_id"], cursors.c["engine_id"]],
            set_={"current": insert.excluded["current"], "order": insert.excluded["order"]},
        ).returning(*cursors.c)
