# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The engine-health repository reads and writes through the ORM seam (#550; no database)."""

from uuid import uuid4

from sqlalchemy.dialects import postgresql

from tests.fakes.orm import FakeOrm, FakeResult
from vibey.infrastructure.engine.repositories.postgres_engine_health_repository import (
    PostgresEngineHealthRepository,
)


def _row() -> dict[str, object]:
    return {
        "project_id": uuid4(),
        "engine_id": "claudeloop",
        "installed": True,
        "version": "1",
        "conformance_ok": True,
        "conformance_at": None,
        "auth_ok_at": None,
        "circuit": "closed",
        "capacity_state": None,
        "resets_at": None,
        "probe_next_at": None,
        "probe_attempt": 0,
        "consecutive_fail": 0,
        "ewma_failure": 0.0,
        "cost_usd_cycle": 0,
        "selected_count": 0,
    }


async def test_reads_go_through_the_seam() -> None:
    row = _row()
    orm = FakeOrm(FakeResult([row]), FakeResult(), FakeResult([row]))
    repo = PostgresEngineHealthRepository(orm)

    found = await repo.get(uuid4(), "claudeloop")

    assert found is not None and found.project_id == row["project_id"]
    assert await repo.get(uuid4(), "claudeloop") is None
    (listed,) = await repo.list_for_project(uuid4())
    assert listed == found
    assert "ORDER BY engine_health.engine_id" in str(
        orm.connection.statements[2].compile(dialect=postgresql.dialect())  # type: ignore[attr-defined]
    )


async def test_upsert_is_one_insert_on_conflict_update() -> None:
    row = _row()
    orm = FakeOrm(FakeResult([row]), FakeResult([row]), FakeResult([row]))
    repo = PostgresEngineHealthRepository(orm)
    record = await repo.get(uuid4(), "claudeloop")
    assert record is not None

    assert await repo.upsert(record) == record

    # The row is read locked, then written; nothing tracked moved, so no third statement.
    assert len(orm.connection.statements) == 3
    locked = str(orm.connection.statements[1].compile(dialect=postgresql.dialect()))  # type: ignore[attr-defined]
    assert locked.endswith("FOR UPDATE")
    sql = str(orm.connection.statements[2].compile(dialect=postgresql.dialect()))  # type: ignore[attr-defined]
    assert "ON CONFLICT (project_id, engine_id) DO UPDATE SET installed = excluded.installed" in sql
    assert "selected_count = excluded.selected_count RETURNING" in sql
