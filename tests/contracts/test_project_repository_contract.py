# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Contract test: InMemoryProjectRepository behaves like PostgresProjectRepository."""

from pathlib import Path
from uuid import uuid4

import asyncpg
import pytest

from tests.fakes.projects import InMemoryProjectRepository
from vibey.application.engine.services.interfaces.project_repository_interface import (
    ProjectRepositoryInterface,
)
from vibey.domain.engine.models.checkout_held import CheckoutHeld
from vibey.domain.engine.models.phase import Phase
from vibey.infrastructure.engine.repositories.postgres_project_repository import (
    PostgresProjectRepository,
)


@pytest.fixture(params=["fake", "postgres"])
def repo(request: pytest.FixtureRequest, migrated_pool: asyncpg.Pool) -> ProjectRepositoryInterface:
    if request.param == "fake":
        return InMemoryProjectRepository()
    return PostgresProjectRepository(migrated_pool)


async def test_a_new_project_round_trips(repo: ProjectRepositoryInterface, tmp_path: Path) -> None:
    record = await repo.create("p", tmp_path, max_cycles=5, config={"a": (1,)})

    assert (record.phase, record.cycle, record.config) == (Phase.INTAKE, 1, {"a": [1]})
    assert await repo.get(record.project_id) == record
    assert await repo.get(uuid4()) is None
    assert await repo.get_latest() == record
    assert await repo.list_all() == (record,)


async def test_a_live_checkout_is_refused_and_an_abandoned_one_is_free(
    repo: ProjectRepositoryInterface, tmp_path: Path
) -> None:
    holder = await repo.create("p", tmp_path, max_cycles=5, config={})

    with pytest.raises(CheckoutHeld) as refused:
        await repo.create("q", tmp_path, max_cycles=5, config={})
    await repo.transition(holder.project_id, expected=Phase.INTAKE, to=Phase.ABANDONED)
    again = await repo.create("q", tmp_path, max_cycles=5, config={})

    assert (refused.value.holder_id, refused.value.holder_phase) == (holder.project_id, "intake")
    assert again.project_id != holder.project_id


async def test_transition_compare_and_sets(
    repo: ProjectRepositoryInterface, tmp_path: Path
) -> None:
    record = await repo.create("p", tmp_path, max_cycles=5, config={})

    moved = await repo.transition(
        record.project_id, expected=Phase.INTAKE, to=Phase.DESIGN, cycle=6
    )

    assert (moved.phase, moved.cycle) == (Phase.DESIGN, 6)
    with pytest.raises(ValueError, match="is not in expected phase 'intake'"):
        await repo.transition(record.project_id, expected=Phase.INTAKE, to=Phase.DESIGN)
    assert await repo.get(record.project_id) == moved
