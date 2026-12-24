# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Contract: FakeEngineHealthRepository behaves like PostgresEngineHealthRepository."""

from dataclasses import replace
from uuid import UUID, uuid4

import pytest

from tests.contracts.conftest import NewProject
from tests.fakes.engines import FakeEngineHealthRepository
from tests.infrastructure.db.migrated_database import MigratedDatabase
from vibey.application.engine.contracts.engine_health_record import EngineHealthRecord
from vibey.application.engine.services.engine_health_service import EngineHealthService
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.unrecognized_engine_id import UnrecognizedEngineId
from vibey.infrastructure.engine.repositories.postgres_engine_health_repository import (
    PostgresEngineHealthRepository,
)


@pytest.fixture
def repo(database: MigratedDatabase | None) -> object:
    if database is None:
        return FakeEngineHealthRepository()
    return PostgresEngineHealthRepository(database)


async def _record(project_id: UUID, engine_id: EngineId) -> EngineHealthRecord:
    service = EngineHealthService(FakeEngineHealthRepository())
    return await service.get_or_create(project_id, engine_id)


async def test_upsert_then_get_by_engine(repo: object, new_project: NewProject) -> None:
    project = await new_project()
    record = await _record(project, EngineId.CLAUDELOOP)

    assert await repo.get(project, "claudeloop") is None
    assert await repo.upsert(record) == record
    changed = replace(record, selected_count=3, consecutive_fail=1)
    assert await repo.upsert(changed) == changed
    assert await repo.get(project, "claudeloop") == changed
    assert await repo.get(uuid4(), "claudeloop") is None


async def test_the_list_is_one_project_sorted_by_engine(
    repo: object, new_project: NewProject
) -> None:
    project, other = await new_project(), await new_project()
    codex = await repo.upsert(await _record(project, EngineId.CODEXLOOP))
    claude = await repo.upsert(await _record(project, EngineId.CLAUDELOOP))
    await repo.upsert(await _record(other, EngineId.CODEXLOOP))

    assert await repo.list_for_project(project) == (claude, codex)


async def test_what_this_vibey_does_not_know_is_never_written(
    repo: object, new_project: NewProject
) -> None:
    project = await new_project()
    record = await _record(project, EngineId.CLAUDELOOP)

    with pytest.raises(ValueError, match="engine"):
        await repo.upsert(replace(record, engine_id=UnrecognizedEngineId("newloop")))
    with pytest.raises(ValueError, match="circuit"):
        await repo.upsert(replace(record, circuit="ajar"))
    assert await repo.list_for_project(project) == ()
