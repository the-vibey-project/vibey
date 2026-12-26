# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import asdict
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.dialects import postgresql

from vibey.application.engine.contracts.forge_record_row import ForgeRecordRow
from vibey.infrastructure.engine.repositories.interfaces.postgres_forge_record_repository_interface import (
    PostgresForgeRecordRepositoryInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_orm_interface import (
    PostgresOrmInterface,
)
from vibey.infrastructure.engine.repositories.orm_tables import OrmTables


class PostgresForgeRecordRepository(PostgresForgeRecordRepositoryInterface):
    """Declared by `application/engine/services/interfaces/forge_record_sink_interface.py`."""

    def __init__(self, orm: PostgresOrmInterface) -> None:
        self._orm = orm
        self._records = OrmTables().table("forge_record")
        self._captures = OrmTables().table("forge_capture")

    async def chain(self, forge: str, repository: str, forge_class: str) -> Sequence[str]:
        columns = self._records.c
        statement = (
            select(columns["record"])
            .where(
                columns["forge"] == forge,
                columns["repository"] == repository,
                columns["forge_class"] == forge_class,
            )
            .order_by(columns["position"])
        )
        async with self._orm.connect() as conn:
            return tuple((await conn.execute(statement)).scalars())

    async def append(self, rows: Sequence[ForgeRecordRow]) -> int:
        if not rows:
            return 0
        # Only a replayed record is ignored. A taken position is a different record on the
        # same head, and `forge_record_chain` refuses it.
        statement = (
            postgresql.insert(self._records)
            .on_conflict_do_nothing(index_elements=[self._records.c["sha256"]])
            .returning(self._records.c["sha256"])
        )
        async with self._orm.transaction() as conn:
            result = await conn.execute(statement, [asdict(row) for row in rows])
            return len(result.all())

    async def latest_manifest(self, forge: str, repository: str) -> str | None:
        columns = self._captures.c
        statement = (
            select(columns["manifest"])
            .where(columns["forge"] == forge, columns["repository"] == repository)
            .order_by(columns["position"].desc())
            .limit(1)
        )
        async with self._orm.connect() as conn:
            found: str | None = (await conn.execute(statement)).scalar_one_or_none()
        return found

    async def append_manifest(
        self, forge: str, repository: str, captured_at: str, manifest: str
    ) -> int:
        columns = self._captures.c
        last = select(func.coalesce(func.max(columns["position"]), 0)).where(
            columns["forge"] == forge, columns["repository"] == repository
        )
        async with self._orm.transaction() as conn:
            position = int((await conn.execute(last)).scalar_one()) + 1
            await conn.execute(
                postgresql.insert(self._captures).values(
                    forge=forge,
                    repository=repository,
                    position=position,
                    captured_at=datetime.fromisoformat(captured_at),
                    manifest=manifest,
                )
            )
        return position
