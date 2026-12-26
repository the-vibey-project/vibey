# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The queue sampler against a real queue (#658)."""

from uuid import UUID

import asyncpg

from tests.fakes.system import FakeClock
from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.bootstrap.engine.services.bootstrap_support import BootstrapSupport
from vibey.domain.engine.models.metric import Metric
from vibey.domain.engine.models.phase import Phase
from vibey.infrastructure.engine.repositories.job_queue_sampler import JobQueueSampler
from vibey.infrastructure.engine.repositories.postgres_job_repository import PostgresJobRepository
from vibey.infrastructure.engine.repositories.postgres_orm import PostgresOrm


async def test_ready_jobs_are_counted_against_a_real_queue(
    migrated_pool: asyncpg.Pool, project_id: UUID, database_url: str
) -> None:
    repo = PostgresJobRepository(migrated_pool)
    for key in ("one", "two"):
        await repo.enqueue(
            EnqueueRequest(
                project_id=project_id,
                cycle=1,
                phase=Phase.BUILD,
                kind="build.implement",
                idempotency_key=key,
                payload={},
            )
        )
    orm = PostgresOrm.from_dsn(database_url)
    try:
        found = await JobQueueSampler(orm, clock=FakeClock()).collect()
    finally:
        await orm.dispose()

    ready = next(m for m in found if m.subject.name == "postgres.job.ready")
    assert {r.metric: r.value for r in ready.readings}[Metric.DEPTH] == 2


async def test_the_composed_worker_samples_the_queue(
    migrated_pool: asyncpg.Pool, database_url: str
) -> None:
    async with BootstrapSupport.build_app(url=database_url) as resources:
        assert [source.name for source in resources.measurement_sources] == [
            "postgres.job",
            "surfaces",
        ]
