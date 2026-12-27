# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Dispatch generations and outbox rows commit with the job change (#357)."""

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import asyncpg
import pytest

from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.services.interfaces.job_repository_interface import (
    JobRepositoryInterface,
)
from vibey.domain.engine.models.dispatch_verdict import DispatchVerdict
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.services.dispatch_miss_policy import DispatchMissPolicy
from vibey.domain.engine.services.job_dispatch import JobDispatch
from vibey.infrastructure.engine.repositories.dispatch_outbox_writer import (
    DispatchOutboxWriter,
)
from vibey.infrastructure.engine.repositories.dispatching_job_records import (
    DispatchingJobRecords,
)

LEASE = timedelta(seconds=30)


def _request(project_id: UUID, subject: str, **overrides: object) -> EnqueueRequest:
    fields: dict[str, object] = {
        "project_id": project_id,
        "cycle": 1,
        "phase": Phase.BUILD,
        "kind": "build.implement",
        "idempotency_key": subject,
        "payload": {},
    }
    return EnqueueRequest(**{**fields, **overrides})  # type: ignore[arg-type]


def _records(pool: asyncpg.Pool):  # type: ignore[no-untyped-def]
    async def written() -> list[tuple[UUID, int]]:
        rows = await pool.fetch(
            "SELECT payload->>'job_id' AS job, (payload->>'dispatch_seq')::int AS seq "
            "FROM job_outbox ORDER BY created_at, id"
        )
        return [(UUID(row["job"]), row["seq"]) for row in rows]

    return DispatchingJobRecords(pool, writer=DispatchOutboxWriter()), written


async def test_claimable_enqueue_writes_one_dispatch(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    records, written = _records(migrated_pool)
    job = await records.enqueue(_request(project_id, "a"))

    assert await written() == [(job.id, 1)]


async def test_replayed_enqueue_writes_nothing_more(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    records, written = _records(migrated_pool)
    job = await records.enqueue(_request(project_id, "a"))
    await records.enqueue(_request(project_id, "a"))

    assert await written() == [(job.id, 1)]


async def test_blocked_enqueue_writes_no_dispatch(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    records, written = _records(migrated_pool)
    first = await records.enqueue(_request(project_id, "a"))
    await records.enqueue(_request(project_id, "b", depends_on=(first.id,)))

    assert await written() == [(first.id, 1)]


async def test_batch_dispatches_only_its_claimable_rows(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    records, written = _records(migrated_pool)
    first, _ = await records.enqueue_batch(
        (_request(project_id, "a"), _request(project_id, "b", depends_on_keys=("a",)))
    )

    assert await written() == [(first.id, 1)]


async def test_rolled_back_batch_leaves_no_outbox_rows(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    records, written = _records(migrated_pool)
    with pytest.raises(LookupError):
        await records.enqueue_batch(
            (_request(project_id, "a"), _request(project_id, "b", depends_on_keys=("gone",)))
        )

    assert await written() == []


async def test_ack_releases_the_dependents_it_unblocks(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    records, written = _records(migrated_pool)
    first, second = await records.enqueue_batch(
        (_request(project_id, "a"), _request(project_id, "b", depends_on_keys=("a",)))
    )
    assert await records.claim(project_id, owner="w1", lease=LEASE) is not None

    acked, released = await records.ack_and_release(first.id, owner="w1")

    assert acked is True
    assert [(d.job_id, d.dispatch_seq) for d in released] == [(second.id, 1)]
    assert await written() == [(first.id, 1), (second.id, 1)]


async def test_non_owner_ack_releases_nothing(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    records, written = _records(migrated_pool)
    first, _ = await records.enqueue_batch(
        (_request(project_id, "a"), _request(project_id, "b", depends_on_keys=("a",)))
    )
    assert await records.claim(project_id, owner="w1", lease=LEASE) is not None

    assert await records.ack_and_release(first.id, owner="other") == (False, ())
    assert await records.ack(first.id, owner="other") is False
    assert await written() == [(first.id, 1)]


async def test_second_of_two_dependencies_releases(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    records, written = _records(migrated_pool)
    one = await records.enqueue(_request(project_id, "one"))
    two = await records.enqueue(_request(project_id, "two"))
    both = await records.enqueue(_request(project_id, "both", depends_on=(one.id, two.id)))
    released = []
    for _ in range(2):
        claimed = await records.claim(project_id, owner="w1", lease=LEASE)
        assert claimed is not None
        released += [d.job_id for d in (await records.ack_and_release(claimed.id, owner="w1"))[1]]

    assert released == [both.id]


async def test_records_satisfy_the_job_repository_protocol(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    records, _ = _records(migrated_pool)

    assert isinstance(records, JobRepositoryInterface)


def _named(job: JobRecord, seq: int) -> JobDispatch:
    return JobDispatch(job.id, job.project_id, seq, job.kind, job.run_after)


async def test_claim_dispatched_hits_and_leases(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    records, written = _records(migrated_pool)
    job = await records.enqueue(_request(project_id, "a"))

    claimed = await records.claim_dispatched(_named(job, 1), owner="w1", lease=LEASE)

    assert claimed is not None
    assert (claimed.state, claimed.lease_owner, claimed.attempts) == (JobState.LEASED, "w1", 1)


async def test_claim_dispatched_takes_over_an_expired_lease(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    records, _ = _records(migrated_pool)
    job = await records.enqueue(_request(project_id, "a"))
    await records.claim_dispatched(_named(job, 1), owner="w1", lease=-LEASE)

    taken = await records.claim_dispatched(_named(job, 1), owner="w2", lease=LEASE)

    assert taken is not None and taken.lease_owner == "w2"
    assert await records.ack(job.id, owner="w1") is False


@pytest.mark.parametrize("cause", ["generation", "project", "lease", "not_due", "deps"])
async def test_claim_dispatched_misses_each_way(
    migrated_pool: asyncpg.Pool, project_id: UUID, cause: str
) -> None:
    records, _ = _records(migrated_pool)
    if cause == "deps":
        first = await records.enqueue(_request(project_id, "first"))
        job = await records.enqueue(_request(project_id, "a", depends_on=(first.id,)))
    else:
        later = datetime.now(UTC) + timedelta(hours=1)
        job = await records.enqueue(
            _request(project_id, "a", run_after=later if cause == "not_due" else None)
        )
    if cause == "lease":
        await records.claim_dispatched(_named(job, 1), owner="w1", lease=LEASE)
    seq = 2 if cause == "generation" else (0 if cause == "deps" else 1)
    named = _named(job, seq or 1)
    if cause == "project":
        named = JobDispatch(job.id, uuid4(), 1, job.kind, job.run_after)

    assert await records.claim_dispatched(named, owner="w2", lease=LEASE) is None


async def test_snapshot_reports_deps_and_lease(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    records, _ = _records(migrated_pool)
    first = await records.enqueue(_request(project_id, "first"))
    blocked = await records.enqueue(_request(project_id, "a", depends_on=(first.id,)))
    await records.claim_dispatched(_named(first, 1), owner="w1", lease=LEASE)

    held = await records.snapshot(first.id)
    waiting = await records.snapshot(blocked.id)

    assert held is not None and waiting is not None
    assert (held.state, held.dispatch_seq, held.deps_met) == ("leased", 1, True)
    assert held.lease_expires_at is not None
    assert (waiting.dispatch_seq, waiting.deps_met) == (0, False)
    assert await records.snapshot(uuid4()) is None


async def test_snapshot_feeds_the_miss_policy(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    records, _ = _records(migrated_pool)
    job = await records.enqueue(_request(project_id, "a"))
    await records.claim_dispatched(_named(job, 1), owner="w1", lease=LEASE)

    decision = DispatchMissPolicy().decide(await records.snapshot(job.id), 1, datetime.now(UTC))

    assert decision.verdict is DispatchVerdict.REDELAY
    assert DispatchMissPolicy().decide(None, 1, datetime.now(UTC)).verdict is DispatchVerdict.DROP


async def test_mark_dispatched_ignores_a_stale_generation(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    records, _ = _records(migrated_pool)
    job = await records.enqueue(_request(project_id, "a"))

    assert await records.mark_dispatched(job.id, 2) is False
    assert await records.mark_dispatched(job.id, 1) is True
