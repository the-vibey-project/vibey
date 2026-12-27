# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Dispatch generations and outbox rows commit with the job change (#357)."""

import asyncio
import json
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
from vibey.infrastructure.engine.repositories.ledgered_dispatch_outbox_writer import (
    LedgeredDispatchOutboxWriter,
)
from vibey.infrastructure.engine.repositories.postgres_job_repository import (
    PostgresJobRepository,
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


async def test_sweep_dispatches_the_seq_zero_race_and_takes_at_most_limit(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    records, written = _records(migrated_pool)
    first = await records.enqueue(_request(project_id, "a"))
    soon = await records.enqueue(_request(project_id, "b", depends_on=(first.id,)))
    after = await records.enqueue(_request(project_id, "c", depends_on=(first.id,)))
    await migrated_pool.execute("UPDATE job SET state = 'succeeded' WHERE id = $1", first.id)

    assert await records.sweep_lost(redispatch_after=LEASE, limit=1) == 1
    assert await records.sweep_lost(redispatch_after=LEASE, limit=10) == 1
    assert await records.sweep_lost(redispatch_after=LEASE, limit=10) == 0
    assert {job for job, _ in await written()} == {first.id, soon.id, after.id}


async def test_sweep_duplicates_an_old_dispatch_at_the_same_generation(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    records, written = _records(migrated_pool)
    job = await records.enqueue(_request(project_id, "a"))
    assert await records.sweep_lost(redispatch_after=LEASE, limit=10) == 0
    await records.mark_dispatched(job.id, 1)
    await migrated_pool.execute("UPDATE job SET dispatched_at = now() - interval '1 hour'")

    assert await records.sweep_lost(redispatch_after=LEASE, limit=10) == 1
    assert await records.sweep_lost(redispatch_after=LEASE, limit=10) == 0

    assert await written() == [(job.id, 1), (job.id, 1)]
    keys = await migrated_pool.fetch("SELECT idempotency_key FROM job_outbox")
    assert any(row[0].startswith(f"dispatch:{job.id}:1:sweep:") for row in keys)


async def test_park_dead_letter_parks_only_a_claimable_row_and_notifies(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    records, _ = _records(migrated_pool)
    job = await records.enqueue(_request(project_id, "a"))
    received: asyncio.Queue[str] = asyncio.Queue()

    def heard(_conn: object, _pid: int, _channel: str, payload: str) -> None:
        received.put_nowait(payload)

    async with migrated_pool.acquire() as listener:
        await listener.add_listener("vibey_gate_raised", heard)
        try:
            assert await records.park_dead_letter(_named(job, 2), delivery_limit=20) is False
            await records.claim_dispatched(_named(job, 1), owner="w1", lease=LEASE)
            assert await records.park_dead_letter(_named(job, 1), delivery_limit=20) is False
            await migrated_pool.execute(
                "UPDATE job SET lease_expires_at = now() - interval '1 second'"
            )
            assert await records.park_dead_letter(_named(job, 1), delivery_limit=20) is True
            assert await records.park_dead_letter(_named(job, 1), delivery_limit=20) is False
            notified = await asyncio.wait_for(received.get(), 5)
        finally:
            await listener.remove_listener("vibey_gate_raised", heard)

    row = await migrated_pool.fetchrow("SELECT state, attempts, lease_owner FROM job")
    assert tuple(row) == ("awaiting_human", 0, None)
    gate = await migrated_pool.fetchrow("SELECT gate_id, kind, prompt FROM human_gate")
    assert (str(gate["gate_id"]), gate["kind"]) == (notified, "delivery_exhausted")
    assert "delivered 20 times" in gate["prompt"]


async def _claimed(records, project_id: UUID, subject: str = "a", **overrides: object) -> JobRecord:  # type: ignore[no-untyped-def]
    job = await records.enqueue(_request(project_id, subject, **overrides))
    claimed = await records.claim_dispatched(
        JobDispatch(job.id, project_id, 1, job.kind, job.run_after), owner="w1", lease=LEASE
    )
    assert claimed is not None
    return claimed


async def _row(pool: asyncpg.Pool, job_id: UUID) -> asyncpg.Record:
    return await pool.fetchrow(
        "SELECT state::text, dispatch_seq, dispatched_at, run_after, attempts FROM job "
        "WHERE id = $1",
        job_id,
    )


async def _outbox(pool: asyncpg.Pool, job_id: UUID, seq: int) -> JobDispatch | None:
    payload = await pool.fetchval(
        "SELECT payload FROM job_outbox WHERE idempotency_key = $1", f"dispatch:{job_id}:{seq}"
    )
    return None if payload is None else JobDispatch.job_dispatch_codec().decode(json.loads(payload))


async def _expire(pool: asyncpg.Pool, job_id: UUID) -> None:
    await pool.execute(
        "UPDATE job SET lease_expires_at = now() - interval '1 second' WHERE id = $1", job_id
    )


async def test_nack_with_attempts_left_redispatches_at_run_after(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    records, _ = _records(migrated_pool)
    job = await _claimed(records, project_id, max_attempts=3)
    await records.mark_dispatched(job.id, 1)

    assert await records.nack(job.id, owner="w1", error={"reason": "boom"}) is True

    row = await _row(migrated_pool, job.id)
    assert (row["state"], row["dispatch_seq"], row["dispatched_at"]) == ("ready", 2, None)
    sent = await _outbox(migrated_pool, job.id, 2)
    assert sent is not None and sent.not_before == row["run_after"]


async def test_nack_at_the_last_attempt_fails_without_dispatch(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    records, _ = _records(migrated_pool)
    job = await _claimed(records, project_id, max_attempts=1)

    assert await records.nack(job.id, owner="w1", error={"reason": "boom"}) is True

    row = await _row(migrated_pool, job.id)
    assert (row["state"], row["dispatch_seq"]) == ("failed", 1)
    assert await _outbox(migrated_pool, job.id, 2) is None


async def test_defer_redispatches_at_retry_at(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    records, _ = _records(migrated_pool)
    job = await _claimed(records, project_id)
    retry_at = datetime.now(UTC) + timedelta(hours=1)

    assert await records.defer(job.id, owner="w1", retry_at=retry_at, error={"r": "c"}) is True

    assert (await _row(migrated_pool, job.id))["dispatch_seq"] == 2
    sent = await _outbox(migrated_pool, job.id, 2)
    assert sent is not None and sent.not_before == retry_at


async def test_reap_redispatches_and_still_parks_exhausted(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    records, _ = _records(migrated_pool)
    assert await records.reap() == 0
    a = await _claimed(records, project_id, "a", max_attempts=3)
    b = await _claimed(records, project_id, "b", max_attempts=1)
    await _expire(migrated_pool, a.id)
    await _expire(migrated_pool, b.id)

    assert await records.reap() == 2

    row = await _row(migrated_pool, a.id)
    assert (row["state"], row["dispatch_seq"], row["dispatched_at"]) == ("ready", 2, None)
    sent = await _outbox(migrated_pool, a.id, 2)
    assert sent is not None and sent.not_before == row["run_after"]
    parked = await _row(migrated_pool, b.id)
    assert (parked["state"], parked["attempts"]) == ("awaiting_human", 0)
    assert await _outbox(migrated_pool, b.id, 2) is None


async def test_a_reaped_undispatched_row_gets_no_dispatch(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    """The PostgreSQL backend never gives a row a generation, so its reap writes none."""
    plain = PostgresJobRepository(migrated_pool)
    job = await plain.enqueue(_request(project_id, "a"))
    await plain.claim(project_id, owner="w1", lease=LEASE)
    await _expire(migrated_pool, job.id)

    assert await plain.reap() == 1

    assert (await _row(migrated_pool, job.id))["dispatch_seq"] == 0
    assert await migrated_pool.fetchval("SELECT count(*) FROM job_outbox") == 0


async def test_a_refused_settle_writes_no_dispatch(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    records, written = _records(migrated_pool)
    job = await _claimed(records, project_id)
    error = {"r": "x"}

    assert await records.nack(job.id, owner="w2", error=error) is False
    assert await records.defer(job.id, owner="w2", retry_at=job.run_after, error=error) is False

    assert (await _row(migrated_pool, job.id))["state"] == "leased"
    assert await written() == [(job.id, 1)]


async def test_stale_owner_ack_after_reap_is_refused(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    records, _ = _records(migrated_pool)
    job = await _claimed(records, project_id)
    await _expire(migrated_pool, job.id)
    await records.reap()
    sent = await _outbox(migrated_pool, job.id, 2)
    assert sent is not None
    assert await records.claim_dispatched(sent, owner="w2", lease=LEASE) is not None

    assert await records.ack(job.id, owner="w1") is False
    assert await records.ack(job.id, owner="w2") is True


async def test_the_dispatching_transitions_are_ledgered_like_the_queues_own(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    records, _ = _records(migrated_pool)
    job = await records.enqueue(_request(project_id, "a"))

    for seq, settle in enumerate(("nack", "defer", "ack"), start=1):
        dispatch = JobDispatch(job.id, project_id, seq, job.kind, datetime.now(UTC))
        assert await records.claim_dispatched(dispatch, owner="w", lease=LEASE)
        if settle == "nack":
            assert await records.nack(job.id, owner="w", error={"reason": "x"})
            await migrated_pool.execute("UPDATE job SET run_after = now()")
        elif settle == "defer":
            assert await records.defer(
                job.id, owner="w", retry_at=datetime.now(UTC), error={"reason": "x"}
            )
        else:
            assert await records.ack(job.id, owner="w")
    assert not await records.ack(job.id, owner="w")

    rows = await migrated_pool.fetch(
        "SELECT kind FROM event WHERE project_id = $1 AND kind LIKE 'Job%' ORDER BY seq",
        project_id,
    )
    assert [row["kind"] for row in rows] == [
        "JobEnqueued",
        "JobClaimed",
        "JobAttemptFailed",
        "JobClaimed",
        "JobDeferred",
        "JobClaimed",
        "JobSucceeded",
    ]


def _ledgered(pool: asyncpg.Pool) -> DispatchingJobRecords:
    return DispatchingJobRecords(pool, writer=LedgeredDispatchOutboxWriter(DispatchOutboxWriter()))


async def _job_events(pool: asyncpg.Pool) -> list[tuple[str, UUID]]:
    rows = await pool.fetch("SELECT kind, job_id FROM event WHERE kind LIKE 'Job%' ORDER BY seq")
    return [(row["kind"], row["job_id"]) for row in rows]


async def test_a_claimable_enqueue_ledgers_its_dispatch_after_the_enqueue(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    job = await _ledgered(migrated_pool).enqueue(_request(project_id, "a"))

    assert await _job_events(migrated_pool) == [("JobEnqueued", job.id), ("JobDispatched", job.id)]


async def test_an_ack_ledgers_the_released_dependents_dispatch(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    records = _ledgered(migrated_pool)
    first = await _claimed(records, project_id, "a")
    second = await records.enqueue(_request(project_id, "b", depends_on=(first.id,)))

    assert await records.ack(first.id, owner="w1")

    assert (await _job_events(migrated_pool))[-2:] == [
        ("JobSucceeded", first.id),
        ("JobDispatched", second.id),
    ]


async def test_each_redispatch_is_ledgered_after_the_transition_that_caused_it(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    records = _ledgered(migrated_pool)
    job = await _claimed(records, project_id)

    assert await records.nack(job.id, owner="w1", error={"reason": "x"})

    assert (await _job_events(migrated_pool))[-2:] == [
        ("JobAttemptFailed", job.id),
        ("JobDispatched", job.id),
    ]


async def test_a_reaps_redispatch_is_ledgered_after_the_expiry(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    records = _ledgered(migrated_pool)
    job = await _claimed(records, project_id)
    await _expire(migrated_pool, job.id)

    assert await records.reap() == 1

    assert (await _job_events(migrated_pool))[-2:] == [
        ("JobLeaseExpired", job.id),
        ("JobDispatched", job.id),
    ]


async def _events(pool: asyncpg.Pool, kind: str) -> list[dict[str, object]]:
    rows = await pool.fetch("SELECT payload FROM event WHERE kind = $1 ORDER BY seq", kind)
    return [json.loads(row["payload"]) for row in rows]


async def test_a_dispatched_claim_ledgers_its_generation(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    records = _ledgered(migrated_pool)

    await _claimed(records, project_id)

    [payload] = await _events(migrated_pool, "JobClaimed")
    assert (payload["dispatch_seq"], payload["owner"]) == (1, "w1")


async def test_a_missed_dispatched_claim_ledgers_nothing(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    records = _ledgered(migrated_pool)
    job = await records.enqueue(_request(project_id, "a"))

    assert await records.claim_dispatched(_named(job, 2), owner="w1", lease=LEASE) is None

    assert await _events(migrated_pool, "JobClaimed") == []


async def test_ack_and_release_ledgers_the_completion_before_the_releases(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    records = _ledgered(migrated_pool)
    first = await _claimed(records, project_id, "a")
    second = await records.enqueue(_request(project_id, "b", depends_on=(first.id,)))

    ok, _ = await records.ack_and_release(first.id, owner="w1")

    assert ok
    assert (await _job_events(migrated_pool))[-2:] == [
        ("JobSucceeded", first.id),
        ("JobDispatched", second.id),
    ]


async def test_a_non_owner_ack_and_release_ledgers_nothing(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    records = _ledgered(migrated_pool)
    job = await _claimed(records, project_id)
    before = await _job_events(migrated_pool)

    assert await records.ack_and_release(job.id, owner="w2") == (False, ())

    assert await _job_events(migrated_pool) == before


async def test_a_dead_letter_park_ledgers_job_parked(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    records = _ledgered(migrated_pool)
    job = await records.enqueue(_request(project_id, "a"))

    assert await records.park_dead_letter(_named(job, 1), delivery_limit=20) is True

    [payload] = await _events(migrated_pool, "JobParked")
    assert (payload["reason"], payload["owner"], payload["state"]) == (
        "dead_lettered",
        None,
        "awaiting_human",
    )
    assert await migrated_pool.fetchval("SELECT count(*) FROM human_gate") == 1


async def test_a_stale_dead_letter_park_ledgers_nothing(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    records = _ledgered(migrated_pool)
    job = await records.enqueue(_request(project_id, "a"))

    assert await records.park_dead_letter(_named(job, 2), delivery_limit=20) is False

    assert await _events(migrated_pool, "JobParked") == []
    assert await migrated_pool.fetchval("SELECT count(*) FROM human_gate") == 0


async def test_a_retryable_nack_ledgers_the_failure_then_the_redispatch(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    records = _ledgered(migrated_pool)
    job = await _claimed(records, project_id, max_attempts=3)

    assert await records.nack(job.id, owner="w1", error={"reason": "x"})

    assert (await _job_events(migrated_pool))[-2:] == [
        ("JobAttemptFailed", job.id),
        ("JobDispatched", job.id),
    ]
    [failed] = await _events(migrated_pool, "JobAttemptFailed")
    assert failed["final"] is False
    assert [e["dispatch_seq"] for e in await _events(migrated_pool, "JobDispatched")] == [1, 2]


async def test_a_final_nack_ledgers_the_failure_and_no_dispatch(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    records = _ledgered(migrated_pool)
    job = await _claimed(records, project_id, max_attempts=1)

    assert await records.nack(job.id, owner="w1", error={"reason": "x"})

    assert (await _job_events(migrated_pool))[-1] == ("JobAttemptFailed", job.id)
    [failed] = await _events(migrated_pool, "JobAttemptFailed")
    assert failed["final"] is True
    assert len(await _events(migrated_pool, "JobDispatched")) == 1


async def test_a_stale_nack_ledgers_nothing(migrated_pool: asyncpg.Pool, project_id: UUID) -> None:
    records = _ledgered(migrated_pool)
    job = await _claimed(records, project_id)
    before = await _job_events(migrated_pool)

    assert await records.nack(job.id, owner="w2", error={"reason": "x"}) is False

    assert await _job_events(migrated_pool) == before


async def test_a_defer_ledgers_the_defer_then_the_redispatch_at_retry_at(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    records = _ledgered(migrated_pool)
    job = await _claimed(records, project_id)
    retry_at = datetime.now(UTC) + timedelta(hours=1)

    assert await records.defer(job.id, owner="w1", retry_at=retry_at, error={"reason": "x"})

    assert (await _job_events(migrated_pool))[-2:] == [
        ("JobDeferred", job.id),
        ("JobDispatched", job.id),
    ]
    [deferred] = await _events(migrated_pool, "JobDeferred")
    dispatched = (await _events(migrated_pool, "JobDispatched"))[-1]
    assert deferred["retry_at"] == dispatched["not_before"] == retry_at.isoformat()


async def test_a_reap_ledgers_each_expired_owner_before_its_redispatch(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    records = _ledgered(migrated_pool)
    retryable = await _claimed(records, project_id, "a", max_attempts=3)
    exhausted = await _claimed(records, project_id, "b", max_attempts=1)
    await _expire(migrated_pool, retryable.id)
    await _expire(migrated_pool, exhausted.id)

    assert await records.reap() == 2

    assert (await _job_events(migrated_pool))[-3:] == [
        ("JobLeaseExpired", retryable.id),
        ("JobDispatched", retryable.id),
        ("JobLeaseExpired", exhausted.id),
    ]
    expired = await _events(migrated_pool, "JobLeaseExpired")
    assert [e["expired_owner"] for e in expired] == ["w1", "w1"]


async def test_a_reap_with_nothing_expired_ledgers_nothing(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    records = _ledgered(migrated_pool)
    await _claimed(records, project_id)
    before = await _job_events(migrated_pool)

    assert await records.reap() == 0

    assert await _job_events(migrated_pool) == before
