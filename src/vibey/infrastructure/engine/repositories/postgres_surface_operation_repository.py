# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The intent and result of guarded surface operations (migration 0024).

A backend that cannot deduplicate (a page, an email, a text message) is guarded by
a row written before the effect and settled after it.
"""

from sqlalchemy import func, null, select, update
from sqlalchemy.dialects import postgresql
from sqlalchemy.sql.elements import ColumnElement

from vibey.infrastructure.engine.models.surface_operation_record import SurfaceOperationRecord
from vibey.infrastructure.engine.models.surface_operation_state import SurfaceOperationState
from vibey.infrastructure.engine.repositories.interfaces.postgres_orm_interface import (
    PostgresOrmInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_surface_operation_repository_interface import (
    PostgresSurfaceOperationRepositoryInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.surface_operation_row_mapper_interface import (
    SurfaceOperationRowMapperInterface,
)
from vibey.infrastructure.engine.repositories.orm_tables import OrmTables
from vibey.infrastructure.engine.repositories.surface_operation_row_mapper import (
    SurfaceOperationRowMapper,
)


class PostgresSurfaceOperationRepository(PostgresSurfaceOperationRepositoryInterface):
    def __init__(
        self, orm: PostgresOrmInterface, *, rows: SurfaceOperationRowMapperInterface | None = None
    ) -> None:
        self._orm = orm
        self._rows = SurfaceOperationRowMapper() if rows is None else rows
        self._ops = OrmTables().table("surface_operation")

    def _named(self, surface: str, op_id: str) -> tuple[ColumnElement[bool], ...]:
        return (self._ops.c["surface"] == surface, self._ops.c["op_id"] == op_id)

    async def get(self, surface: str, op_id: str) -> SurfaceOperationRecord | None:
        statement = select(self._ops).where(*self._named(surface, op_id))
        async with self._orm.connect() as conn:
            row = (await conn.execute(statement)).mappings().first()
        return None if row is None else self._rows.to_record(row)

    async def start(
        self,
        *,
        surface: str,
        op_id: str,
        operation: str,
        request_digest: str,
        request_id: str,
        instance: str,
    ) -> bool:
        statement = (
            postgresql.insert(self._ops)
            .values(
                surface=surface,
                op_id=op_id,
                operation=operation,
                request_digest=request_digest,
                state=SurfaceOperationState.STARTED.value,
                request_id=request_id,
                instance=instance,
                attempts=1,
            )
            .on_conflict_do_nothing(index_elements=[self._ops.c["surface"], self._ops.c["op_id"]])
            .returning(self._ops.c["op_id"])
        )
        async with self._orm.transaction() as conn:
            return (await conn.execute(statement)).first() is not None

    async def restart(self, *, surface: str, op_id: str, request_id: str, instance: str) -> bool:
        over = [SurfaceOperationState.FAILED.value, SurfaceOperationState.PARKED.value]
        statement = (
            update(self._ops)
            .where(*self._named(surface, op_id), self._ops.c["state"].in_(over))
            .values(
                state=SurfaceOperationState.STARTED.value,
                attempts=self._ops.c["attempts"] + 1,
                request_id=request_id,
                instance=instance,
                detail="",
                updated_at=func.now(),
            )
            .returning(self._ops.c["op_id"])
        )
        async with self._orm.transaction() as conn:
            return (await conn.execute(statement)).first() is not None

    async def finish(
        self,
        *,
        surface: str,
        op_id: str,
        state: SurfaceOperationState,
        result: object = None,
        detail: str = "",
        expected: SurfaceOperationState | None = None,
    ) -> bool:
        if state is SurfaceOperationState.STARTED:
            raise ValueError("an operation is started with start() or restart(), not finish()")
        only = () if expected is None else (self._ops.c["state"] == expected.value,)
        statement = (
            update(self._ops)
            .where(*self._named(surface, op_id), *only)
            .values(
                state=state.value,
                # `null()`, not None: None would store the JSON value `null`.
                result={"value": result} if state is SurfaceOperationState.DONE else null(),
                detail=detail[:2000],
                updated_at=func.now(),
            )
            .returning(self._ops.c["op_id"])
        )
        async with self._orm.transaction() as conn:
            return (await conn.execute(statement)).first() is not None
