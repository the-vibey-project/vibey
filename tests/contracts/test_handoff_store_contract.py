# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Contract test: InMemoryHandoffStore behaves like PostgresHandoffRepository."""

from uuid import uuid4

import pytest
from sqlalchemy.exc import IntegrityError

from tests.contracts.conftest import NewProject
from tests.fakes.ledger import InMemoryHandoffStore
from tests.infrastructure.db.migrated_database import MigratedDatabase
from tests.infrastructure.db.test_handoff_repository import _envelope
from vibey.infrastructure.engine.repositories.interfaces.postgres_handoff_repository_interface import (
    PostgresHandoffRepositoryInterface,
)
from vibey.infrastructure.engine.repositories.postgres_handoff_repository import (
    PostgresHandoffRepository,
)


@pytest.fixture
def store(database: MigratedDatabase | None) -> PostgresHandoffRepositoryInterface:
    if database is None:
        return InMemoryHandoffStore()
    return PostgresHandoffRepository(database)


async def test_a_recorded_handoff_reads_back(
    store: PostgresHandoffRepositoryInterface, new_project: NewProject
) -> None:
    project_id = await new_project()
    envelope = _envelope(project_id)

    handoff_id = await store.record(envelope)

    row = await store.get(handoff_id)
    assert row is not None
    assert (row["to_engine"], row["accepted"], row["from_seq"]) == ("codexloop", True, 1)
    assert row["envelope"]["ledger_ref"]["to_seq"] == 10
    assert await store.list_for_pair(
        project_id, from_engine="claudeloop", to_engine="codexloop"
    ) == (row,)
    assert await store.list_for_pair(project_id, from_engine=None, to_engine="codexloop") == ()
    assert await store.get(uuid4()) is None


async def test_a_handoff_id_is_recorded_once(
    store: PostgresHandoffRepositoryInterface, new_project: NewProject
) -> None:
    project_id = await new_project()
    envelope = _envelope(project_id)
    await store.record(envelope)

    with pytest.raises((ValueError, IntegrityError)):
        await store.record(envelope)

    listed = await store.list_for_pair(project_id, from_engine="claudeloop", to_engine="codexloop")
    assert [r["handoff_id"] for r in listed] == [envelope.handoff_id]
