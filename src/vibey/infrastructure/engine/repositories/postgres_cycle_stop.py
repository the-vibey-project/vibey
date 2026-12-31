# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Stop a cycle's waiting work: what re-planning BUILD and skipping DESIGN both do first."""

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import func, update
from sqlalchemy.ext.asyncio import AsyncConnection

from vibey.infrastructure.engine.repositories.interfaces.postgres_cycle_stop_interface import (
    PostgresCycleStopInterface,
)
from vibey.infrastructure.engine.repositories.orm_tables import OrmTables


class PostgresCycleStop(PostgresCycleStopInterface):
    async def stop(
        self,
        conn: AsyncConnection,
        project_id: UUID,
        job_ids: Sequence[UUID],
        *,
        reason: str,
        by: str,
    ) -> None:
        tables = OrmTables()
        gates = tables.table("human_gate")
        await conn.execute(
            update(gates)
            .where(gates.c["project_id"] == project_id, gates.c["answered_at"].is_(None))
            .values(
                answer={"verdict": "withdrawn", "reason": reason},
                answered_at=func.now(),
                answered_by=by,
            )
        )
        jobs = tables.table("job")
        await conn.execute(
            update(jobs)
            .where(jobs.c["id"].in_(list(job_ids)))
            .values(
                state="cancelled",
                lease_owner=None,
                lease_expires_at=None,
                updated_at=func.now(),
            )
        )
