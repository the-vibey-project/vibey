# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Removing a dependency deletes an edge, so it runs as the database owner on a split
install: the freed job is claimable, and on RabbitMQ it is dispatched."""

from collections.abc import AsyncIterator
from datetime import timedelta
from uuid import UUID, uuid4

import asyncpg
import pytest
import pytest_asyncio
from sqlalchemy.exc import DBAPIError

from tests.infrastructure.db.migrated_database import MigratedDatabase
from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.domain.engine.models.phase import Phase
from vibey.infrastructure.bootstrap.services.async_engine_factory import AsyncEngineFactory
from vibey.infrastructure.engine.repositories.dispatch_outbox_writer import DispatchOutboxWriter
from vibey.infrastructure.engine.repositories.dispatching_job_records import (
    DispatchingJobRecords,
)
from vibey.infrastructure.engine.repositories.postgres_job_repository import PostgresJobRepository


@pytest_asyncio.fixture
async def owner_database(
    owner_pool: asyncpg.Pool, database_url: str
) -> AsyncIterator[MigratedDatabase]:
    engine = AsyncEngineFactory().create(database_url, pool_size=5, max_overflow=5)
    try:
        yield MigratedDatabase(owner_pool, engine)
    finally:
        await engine.dispose()


@pytest.mark.parametrize("dispatching", [False, True])
async def test_a_job_freed_of_its_last_dependency_can_run(
    owner_database: MigratedDatabase, dispatching: bool
) -> None:
    project = await owner_database.fetchval(
        "INSERT INTO project (name, repo_path, config) VALUES ('d', '/tmp/d', '{}') RETURNING id"
    )
    jobs = (
        DispatchingJobRecords(owner_database, writer=DispatchOutboxWriter())
        if dispatching
        else PostgresJobRepository(owner_database)
    )
    first, second = await jobs.enqueue_batch(
        [
            EnqueueRequest(
                project_id=UUID(str(project)),
                cycle=1,
                phase=Phase.BUILD,
                kind="build.implement",
                idempotency_key=key,
                depends_on_keys=after,
            )
            for key, after in (("first", ()), ("second", ("first",)))
        ]
    )
    held = await jobs.claim(first.project_id, owner="w1", lease=timedelta(minutes=5))
    assert held is not None and held.id == first.id

    assert await jobs.remove_dependencies(second.id, (first.id,), {"freed": True})
    assert not await jobs.remove_dependencies(first.id, (), {})  # already running

    freed = await jobs.claim(first.project_id, owner="w2", lease=timedelta(minutes=5))
    assert freed is not None and freed.id == second.id and freed.payload == {"freed": True}
    sent = await owner_database.fetchval("SELECT count(*) FROM job_outbox")
    assert sent == (2 if dispatching else 0)


async def test_another_database_error_is_not_mistaken_for_a_refusal(
    owner_database: MigratedDatabase,
) -> None:
    jobs = PostgresJobRepository(owner_database)

    with pytest.raises(DBAPIError):
        # jsonb cannot hold a NUL character: a data error, not a missing privilege.
        await jobs.remove_dependencies(uuid4(), (), {"bad": "\u0000"})


async def test_a_job_that_still_waits_on_another_is_not_dispatched(
    owner_database: MigratedDatabase,
) -> None:
    project = await owner_database.fetchval(
        "INSERT INTO project (name, repo_path, config) VALUES ('w', '/tmp/w', '{}') RETURNING id"
    )
    jobs = DispatchingJobRecords(owner_database, writer=DispatchOutboxWriter())
    first, _, third = await jobs.enqueue_batch(
        [
            EnqueueRequest(
                project_id=UUID(str(project)),
                cycle=1,
                phase=Phase.BUILD,
                kind="build.implement",
                idempotency_key=key,
                depends_on_keys=after,
            )
            for key, after in (("first", ()), ("second", ()), ("third", ("first", "second")))
        ]
    )

    assert await jobs.remove_dependencies(third.id, (first.id,), {"freed": True})

    sent = await owner_database.fetchval(
        "SELECT count(*) FROM job_outbox WHERE payload->>'job_id' = $1", str(third.id)
    )
    assert sent == 0
