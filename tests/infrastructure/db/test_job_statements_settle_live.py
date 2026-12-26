# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The Core claim and settle statements against a real database (#593)."""

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from tests.infrastructure.db.migrated_database import MigratedDatabase
from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.phase import Phase
from vibey.infrastructure.engine.repositories.job_statements import JobStatements

STATEMENTS = JobStatements()
LEASE = timedelta(seconds=30)


async def enqueue(db: MigratedDatabase, project_id: UUID, key: str) -> UUID:
    request = EnqueueRequest(
        project_id=project_id,
        cycle=1,
        phase=Phase.BUILD,
        kind="build.implement",
        idempotency_key=key,
        max_attempts=2,
    )
    async with db.transaction() as conn:
        row = (await conn.execute(STATEMENTS.insert_job(request))).mappings().one()
    return UUID(str(row["id"]))


async def run(db: MigratedDatabase, statement: Any) -> int:
    async with db.transaction() as conn:
        return int((await conn.execute(statement)).rowcount)


async def claim(db: MigratedDatabase, project_id: UUID) -> UUID | None:
    async with db.transaction() as conn:
        row = (
            (await conn.execute(STATEMENTS.claim(project_id, owner="w", lease=LEASE)))
            .mappings()
            .first()
        )
    return None if row is None else UUID(str(row["id"]))


async def row_of(db: MigratedDatabase, job_id: UUID) -> Any:
    async with db.connect() as conn:
        return (await conn.execute(STATEMENTS.get(job_id))).mappings().one()


async def test_the_claim_takes_the_bumped_job_first_and_never_a_waiting_one(
    migrated_pool: MigratedDatabase, project_id: UUID
) -> None:
    waiting = await enqueue(migrated_pool, project_id, "waiting")
    plain = await enqueue(migrated_pool, project_id, "plain")
    bumped = await enqueue(migrated_pool, project_id, "bumped")
    async with migrated_pool.transaction() as conn:
        await conn.execute(STATEMENTS.insert_dependency(waiting, plain))
    async with migrated_pool.acquire() as raw:
        await raw.execute("UPDATE job SET bump_seq = 1 WHERE id = $1", bumped)

    assert await claim(migrated_pool, project_id) == bumped
    assert await claim(migrated_pool, project_id) == plain
    assert await claim(migrated_pool, project_id) is None

    taken = await row_of(migrated_pool, plain)
    assert (str(taken["state"]), taken["lease_owner"], taken["attempts"]) == ("leased", "w", 1)


async def test_an_abandoned_projects_jobs_are_never_claimed(
    migrated_pool: MigratedDatabase, project_id: UUID
) -> None:
    await enqueue(migrated_pool, project_id, "k")
    async with migrated_pool.acquire() as raw:
        await raw.execute("UPDATE project SET phase = 'abandoned' WHERE id = $1", project_id)

    assert await claim(migrated_pool, project_id) is None


async def test_each_settlement_moves_the_row_as_the_queue_does_today(
    migrated_pool: MigratedDatabase, project_id: UUID
) -> None:
    job = await enqueue(migrated_pool, project_id, "k")
    assert await claim(migrated_pool, project_id) == job

    assert await run(migrated_pool, STATEMENTS.heartbeat(job, owner="w", lease=LEASE)) == 1
    assert await run(migrated_pool, STATEMENTS.heartbeat(job, owner="x", lease=LEASE)) == 0
    engine = STATEMENTS.assign_engine(job, owner="w", engine_id=EngineId.CLAUDELOOP)
    assert await run(migrated_pool, engine) == 1
    more = STATEMENTS.grant_attempts(job, owner="w", max_attempts=2)
    assert await run(migrated_pool, more) == 0

    assert await run(migrated_pool, STATEMENTS.nack(job, owner="w", error={"e": 1})) == 1
    assert str((await row_of(migrated_pool, job))["state"]) == "ready"

    later = datetime.now(UTC) - timedelta(seconds=1)
    async with migrated_pool.acquire() as raw:
        await raw.execute("UPDATE job SET run_after = now() WHERE id = $1", job)
    assert await claim(migrated_pool, project_id) == job
    deferred = STATEMENTS.defer(job, owner="w", retry_at=later, error={"e": 2})
    assert await run(migrated_pool, deferred) == 1
    after = await row_of(migrated_pool, job)
    assert (after["attempts"], after["run_after"], after["last_error"]) == (1, later, {"e": 2})

    assert await claim(migrated_pool, project_id) == job
    assert await run(migrated_pool, STATEMENTS.nack(job, owner="w", error={})) == 1
    assert str((await row_of(migrated_pool, job))["state"]) == "failed"


async def test_park_ack_and_recover(migrated_pool: MigratedDatabase, project_id: UUID) -> None:
    job = await enqueue(migrated_pool, project_id, "k")
    await claim(migrated_pool, project_id)
    assert await run(migrated_pool, STATEMENTS.park(job, owner="w")) == 1
    parked = await row_of(migrated_pool, job)
    assert (str(parked["state"]), parked["attempts"]) == ("awaiting_human", 0)

    other = await enqueue(migrated_pool, project_id, "o")
    await claim(migrated_pool, project_id)
    async with migrated_pool.connect() as conn:
        assert await conn.scalar(STATEMENTS.count_leased(project_id)) == 1
    assert await run(migrated_pool, STATEMENTS.recover_leased(None)) == 1
    assert str((await row_of(migrated_pool, other))["state"]) == "ready"

    await claim(migrated_pool, project_id)
    assert await run(migrated_pool, STATEMENTS.ack(other, owner="w")) == 1
    assert str((await row_of(migrated_pool, other))["state"]) == "succeeded"
