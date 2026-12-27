# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The parked surface dead letters (migration 0024): written once, answered once.

No method updates any column but the three that record an answer, so the evidence
of what a lane gave up on is never rewritten.
"""

from dataclasses import fields
from datetime import datetime
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.dialects import postgresql

from vibey.infrastructure.engine.models.surface_dead_letter_entry import SurfaceDeadLetterEntry
from vibey.infrastructure.engine.models.surface_dead_letter_record import SurfaceDeadLetterRecord
from vibey.infrastructure.engine.repositories.interfaces.postgres_orm_interface import (
    PostgresOrmInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_surface_dead_letter_repository_interface import (
    PostgresSurfaceDeadLetterRepositoryInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.surface_dead_letter_row_mapper_interface import (
    SurfaceDeadLetterRowMapperInterface,
)
from vibey.infrastructure.engine.repositories.orm_tables import OrmTables
from vibey.infrastructure.engine.repositories.surface_dead_letter_row_mapper import (
    SurfaceDeadLetterRowMapper,
)


class PostgresSurfaceDeadLetterRepository(PostgresSurfaceDeadLetterRepositoryInterface):
    def __init__(
        self, orm: PostgresOrmInterface, *, rows: SurfaceDeadLetterRowMapperInterface | None = None
    ) -> None:
        self._orm = orm
        self._rows = SurfaceDeadLetterRowMapper() if rows is None else rows
        self._dead = OrmTables().table("surface_dead_letter")

    async def record(self, entry: SurfaceDeadLetterEntry) -> bool:
        values = {field.name: getattr(entry, field.name) for field in fields(entry)}
        # The column holds 2000 characters; a longer detail must not lose the row.
        values["detail"] = entry.detail[:2000]
        values["request"] = dict(entry.request)
        statement = (
            postgresql.insert(self._dead)
            .values(values)
            .on_conflict_do_nothing(
                index_elements=[self._dead.c["surface"], self._dead.c["dedupe_key"]]
            )
            .returning(self._dead.c["id"])
        )
        async with self._orm.transaction() as conn:
            return (await conn.execute(statement)).first() is not None

    async def get(self, dead_letter_id: UUID) -> SurfaceDeadLetterRecord | None:
        statement = select(self._dead).where(self._dead.c["id"] == dead_letter_id)
        async with self._orm.connect() as conn:
            row = (await conn.execute(statement)).mappings().first()
        return None if row is None else self._rows.to_record(row)

    async def recent(
        self, *, surface: str | None = None, include_answered: bool = False, limit: int = 100
    ) -> tuple[SurfaceDeadLetterRecord, ...]:
        if not 1 <= limit <= 1000:
            raise ValueError(f"limit must be between 1 and 1000, not {limit}")
        statement = (
            select(self._dead)
            .order_by(self._dead.c["dead_lettered_at"].desc(), self._dead.c["id"].desc())
            .limit(limit)
        )
        if surface is not None:
            statement = statement.where(self._dead.c["surface"] == surface)
        if not include_answered:
            statement = statement.where(self._dead.c["answered_at"].is_(None))
        async with self._orm.connect() as conn:
            found = (await conn.execute(statement)).mappings().all()
        return tuple(self._rows.to_record(row) for row in found)

    async def mark_answered(
        self,
        dead_letter_id: UUID,
        *,
        answered_by: str,
        requeue_request_id: str | None,
        at: datetime,
    ) -> bool:
        if not answered_by:
            raise ValueError("answered_by must name who answered")
        statement = (
            update(self._dead)
            .where(self._dead.c["id"] == dead_letter_id, self._dead.c["answered_at"].is_(None))
            .values(answered_at=at, answered_by=answered_by, requeue_request_id=requeue_request_id)
            .returning(self._dead.c["id"])
        )
        async with self._orm.transaction() as conn:
            return (await conn.execute(statement)).first() is not None
