# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Through the ORM seam, rewriting the ledger raises instead of silently doing nothing (#605)."""

from uuid import UUID

import pytest
from sqlalchemy import delete, select, update

from tests.infrastructure.db.migrated_database import MigratedDatabase
from vibey.infrastructure.engine.models.append_only_violation import AppendOnlyViolation
from vibey.infrastructure.engine.models.event_orm import EventOrm
from vibey.infrastructure.engine.repositories.orm_tables import OrmTables


async def _seed(db: MigratedDatabase, project_id: UUID) -> None:
    await db.fetchval(
        "SELECT append_event($1, 1, 'intake', 'TurnRequested', NULL, NULL, NULL, $1,"
        " 'agent', now(), '{}'::jsonb, 'd')",
        project_id,
    )


async def _kinds(db: MigratedDatabase, project_id: UUID) -> list[str]:
    rows = await db.fetch("SELECT kind FROM event WHERE project_id = $1", project_id)
    return [row["kind"] for row in rows]


@pytest.mark.parametrize("verb", ["update", "delete"])
async def test_a_core_rewrite_of_the_ledger_is_refused(
    migrated_pool: MigratedDatabase, project_id: UUID, verb: str
) -> None:
    await _seed(migrated_pool, project_id)
    events = OrmTables().table("event")
    statement = update(events).values(kind="x") if verb == "update" else delete(events)

    with pytest.raises(AppendOnlyViolation) as refused:
        async with migrated_pool.transaction() as conn:
            await conn.execute(statement)

    assert refused.value.table == "event"
    assert await _kinds(migrated_pool, project_id) == ["TurnRequested"]


async def test_an_orm_session_cannot_rewrite_an_event(
    migrated_pool: MigratedDatabase, project_id: UUID
) -> None:
    await _seed(migrated_pool, project_id)

    async with migrated_pool.session() as session:
        stored = (
            await session.execute(
                select(EventOrm).where(EventOrm.__table__.c.project_id == project_id)
            )  # type: ignore[attr-defined]
        ).scalar_one()
        stored.kind = "x"
        with pytest.raises(AppendOnlyViolation):
            await session.commit()

    assert await _kinds(migrated_pool, project_id) == ["TurnRequested"]


async def test_other_tables_update_normally(
    migrated_pool: MigratedDatabase, project_id: UUID
) -> None:
    projects = OrmTables().table("project")

    async with migrated_pool.transaction() as conn:
        result = await conn.execute(
            update(projects).where(projects.c["id"] == project_id).values(name="renamed")
        )

    assert result.rowcount == 1
