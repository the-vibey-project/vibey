# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Tests for infrastructure/db/rotation_cursor_repository.py against real Postgres.

Requires VIBEY_TEST_DATABASE_URL (or defaults to localhost vibey_test).
"""

from dataclasses import replace
from uuid import UUID, uuid4

import asyncpg
import pytest
from sqlalchemy.exc import IntegrityError

from vibey.application.engine.contracts.rotation_cursor import RotationCursor
from vibey.domain.engine.models.engine_id import EngineId
from vibey.infrastructure.engine.repositories.interfaces.postgres_orm_interface import (
    PostgresOrmInterface,
)
from vibey.infrastructure.engine.repositories.postgres_rotation_cursor_repository import (
    PostgresRotationCursorRepository,
)


async def test_get_returns_none_when_not_initialized(
    orm: PostgresOrmInterface, orm_project_id: UUID
) -> None:
    repo = PostgresRotationCursorRepository(orm)
    result = await repo.get(orm_project_id, EngineId.CLAUDELOOP)
    assert result is None


async def test_upsert_then_get_round_trips(orm: PostgresOrmInterface, orm_project_id: UUID) -> None:
    repo = PostgresRotationCursorRepository(orm)
    cursor = RotationCursor(
        project_id=orm_project_id,
        engine_id=EngineId.CLAUDELOOP,
        current=5,
        order=0,
    )

    written = await repo.upsert(cursor)
    fetched = await repo.get(orm_project_id, EngineId.CLAUDELOOP)

    assert fetched is not None
    assert fetched.project_id == orm_project_id
    assert fetched.engine_id == EngineId.CLAUDELOOP
    assert fetched.current == 5
    assert fetched.order == 0
    assert written == fetched


async def test_upsert_overwrites_existing(migrated_pool: asyncpg.Pool, project_id: UUID) -> None:
    repo = PostgresRotationCursorRepository(migrated_pool)
    c1 = RotationCursor(project_id=project_id, engine_id=EngineId.CLAUDELOOP, current=0, order=0)
    c2 = RotationCursor(project_id=project_id, engine_id=EngineId.CLAUDELOOP, current=10, order=1)

    await repo.upsert(c1)
    await repo.upsert(c2)

    fetched = await repo.get(project_id, EngineId.CLAUDELOOP)
    assert fetched is not None
    assert fetched.current == 10
    assert fetched.order == 1

    async with migrated_pool.acquire() as conn:
        count = await conn.fetchval(
            "SELECT count(*) FROM rotation_cursor WHERE project_id = $1 AND engine_id = $2",
            project_id,
            EngineId.CLAUDELOOP.value,
        )
    assert count == 1


async def test_list_for_project_returns_ordered(
    orm: PostgresOrmInterface, orm_project_id: UUID
) -> None:
    repo = PostgresRotationCursorRepository(orm)
    await repo.upsert(
        RotationCursor(project_id=orm_project_id, engine_id=EngineId.CODEXLOOP, current=0, order=2)
    )
    await repo.upsert(
        RotationCursor(project_id=orm_project_id, engine_id=EngineId.CLAUDELOOP, current=0, order=0)
    )
    await repo.upsert(
        RotationCursor(project_id=orm_project_id, engine_id=EngineId.GPTOSSLOOP, current=0, order=1)
    )

    cursors = await repo.list_for_project(orm_project_id)

    assert len(cursors) == 3
    assert [c.order for c in cursors] == [0, 1, 2]
    assert cursors[0].engine_id == EngineId.CLAUDELOOP
    assert cursors[1].engine_id == EngineId.GPTOSSLOOP
    assert cursors[2].engine_id == EngineId.CODEXLOOP


async def test_list_for_project_returns_empty_when_no_cursors(
    orm: PostgresOrmInterface, orm_project_id: UUID
) -> None:
    repo = PostgresRotationCursorRepository(orm)
    cursors = await repo.list_for_project(orm_project_id)
    assert cursors == ()


async def test_update_many_updates_all_atomically(
    orm: PostgresOrmInterface, orm_project_id: UUID
) -> None:
    repo = PostgresRotationCursorRepository(orm)
    await repo.upsert(
        RotationCursor(project_id=orm_project_id, engine_id=EngineId.CLAUDELOOP, current=0, order=0)
    )
    await repo.upsert(
        RotationCursor(project_id=orm_project_id, engine_id=EngineId.CODEXLOOP, current=0, order=1)
    )

    updated = await repo.update_many(
        orm_project_id,
        (
            RotationCursor(
                project_id=orm_project_id, engine_id=EngineId.CLAUDELOOP, current=3, order=0
            ),
            RotationCursor(
                project_id=orm_project_id, engine_id=EngineId.CODEXLOOP, current=-2, order=1
            ),
        ),
    )

    assert len(updated) == 2
    fetched = await repo.list_for_project(orm_project_id)
    by_id = {c.engine_id: c for c in fetched}
    assert by_id[EngineId.CLAUDELOOP].current == 3
    assert by_id[EngineId.CODEXLOOP].current == -2


async def test_initialize_for_project_creates_cursors(
    orm: PostgresOrmInterface, orm_project_id: UUID
) -> None:
    repo = PostgresRotationCursorRepository(orm)
    engines = (EngineId.CLAUDELOOP, EngineId.CODEXLOOP, EngineId.GPTOSSLOOP)

    cursors = await repo.initialize_for_project(orm_project_id, engines)

    assert len(cursors) == 3
    for i, cursor in enumerate(cursors):
        assert cursor.project_id == orm_project_id
        assert cursor.current == 0
        assert cursor.order == i


async def test_initialize_for_project_is_idempotent(
    orm: PostgresOrmInterface, orm_project_id: UUID
) -> None:
    repo = PostgresRotationCursorRepository(orm)
    engines = (EngineId.CLAUDELOOP, EngineId.CODEXLOOP)

    await repo.initialize_for_project(orm_project_id, engines)
    await repo.upsert(
        RotationCursor(
            project_id=orm_project_id, engine_id=EngineId.CLAUDELOOP, current=99, order=0
        )
    )
    second = await repo.initialize_for_project(orm_project_id, engines)

    assert len(second) == 2
    by_id = {c.engine_id: c for c in second}
    assert by_id[EngineId.CLAUDELOOP].current == 99


async def test_initialize_adds_new_engines_without_resetting_existing(
    orm: PostgresOrmInterface, orm_project_id: UUID
) -> None:
    repo = PostgresRotationCursorRepository(orm)
    await repo.initialize_for_project(orm_project_id, (EngineId.CLAUDELOOP,))
    await repo.upsert(
        RotationCursor(
            project_id=orm_project_id, engine_id=EngineId.CLAUDELOOP, current=42, order=0
        )
    )

    cursors = await repo.initialize_for_project(
        orm_project_id, (EngineId.CLAUDELOOP, EngineId.CODEXLOOP)
    )

    by_id = {c.engine_id: c for c in cursors}
    assert by_id[EngineId.CLAUDELOOP].current == 42
    assert by_id[EngineId.CODEXLOOP].current == 0


async def test_fk_constraint_with_cascade_exists(
    migrated_pool: asyncpg.Pool,
) -> None:
    async with migrated_pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            SELECT confdeltype
            FROM pg_constraint
            WHERE conname = 'rotation_cursor_project_id_fkey'
            """,
        )
    assert row is not None
    assert row["confdeltype"] == b"c"  # 'c' = CASCADE (asyncpg returns bytes for char)


async def test_a_failing_second_write_leaves_the_first_cursor_unchanged(
    orm: PostgresOrmInterface, orm_project_id: UUID
) -> None:
    """One transaction: the second cursor names a project that does not exist."""
    repo = PostgresRotationCursorRepository(orm)
    (first,) = await repo.initialize_for_project(orm_project_id, (EngineId.CLAUDELOOP,))

    with pytest.raises(IntegrityError):
        await repo.update_many(
            orm_project_id,
            (replace(first, current=9), replace(first, project_id=uuid4())),
        )

    assert await repo.list_for_project(orm_project_id) == (first,)
