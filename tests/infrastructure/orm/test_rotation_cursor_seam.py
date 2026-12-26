# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The rotation-cursor repository reads and writes through the ORM seam (#551; no database)."""

from uuid import uuid4

from sqlalchemy.dialects import postgresql

from tests.fakes.orm import FakeOrm, FakeResult
from vibey.application.engine.contracts.rotation_cursor import RotationCursor
from vibey.domain.engine.models.engine_id import EngineId
from vibey.infrastructure.engine.repositories.postgres_rotation_cursor_repository import (
    PostgresRotationCursorRepository,
)


def _sql(statement: object) -> str:
    return str(statement.compile(dialect=postgresql.dialect()))  # type: ignore[attr-defined]


def _row() -> dict[str, object]:
    return {"project_id": uuid4(), "engine_id": "claudeloop", "current": 2, "order": 0}


async def test_reads_go_through_the_seam() -> None:
    orm = FakeOrm(FakeResult([_row()]), FakeResult(), FakeResult([_row()]))
    repo = PostgresRotationCursorRepository(orm)

    found = await repo.get(uuid4(), EngineId.CLAUDELOOP)

    assert found is not None and found.current == 2
    assert await repo.get(uuid4(), EngineId.CLAUDELOOP) is None
    assert len(await repo.list_for_project(uuid4())) == 1
    assert 'ORDER BY rotation_cursor."order"' in _sql(orm.connection.statements[2])


async def test_every_writer_uses_the_one_upsert() -> None:
    orm = FakeOrm(FakeResult([_row()]), FakeResult([_row()]), FakeResult([_row()]))
    repo = PostgresRotationCursorRepository(orm)
    cursor = RotationCursor(uuid4(), EngineId.CLAUDELOOP, 2, 0)

    await repo.upsert(cursor)
    assert len(await repo.update_many(cursor.project_id, (cursor, cursor))) == 2

    written = [_sql(statement) for statement in orm.connection.statements]
    assert len(set(written)) == 1
    assert "DO UPDATE SET current = excluded.current" in written[0]


async def test_initialising_inserts_what_is_missing_then_reads_every_cursor() -> None:
    orm = FakeOrm(FakeResult(), FakeResult([_row()]))
    repo = PostgresRotationCursorRepository(orm)

    assert len(await repo.initialize_for_project(uuid4(), (EngineId.CLAUDELOOP,))) == 1

    insert, read = (_sql(statement) for statement in orm.connection.statements)
    assert "ON CONFLICT (project_id, engine_id) DO NOTHING" in insert
    assert read.startswith("SELECT")
