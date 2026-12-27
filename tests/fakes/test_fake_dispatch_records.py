# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The in-memory dispatch records behave as the PostgreSQL ones do."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest

from tests.fakes.dispatch_records import FakeDispatchingJobRecords, FakeDispatchOutboxWriter
from tests.fakes.queue import InMemoryQueueStore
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


PROJECT = uuid4()


def _records():  # type: ignore[no-untyped-def]
    writer = FakeDispatchOutboxWriter()

    async def written() -> list[tuple[UUID, int]]:
        return [(d.job_id, d.dispatch_seq) for d in writer.written]

    return FakeDispatchingJobRecords(writer=writer), written


async def test_claimable_enqueue_writes_one_dispatch() -> None:
    records, written = _records()
    job = await records.enqueue(_request(PROJECT, "a"))

    assert await written() == [(job.id, 1)]


async def test_replayed_enqueue_writes_nothing_more() -> None:
    records, written = _records()
    job = await records.enqueue(_request(PROJECT, "a"))
    await records.enqueue(_request(PROJECT, "a"))

    assert await written() == [(job.id, 1)]


async def test_blocked_enqueue_writes_no_dispatch() -> None:
    records, written = _records()
    first = await records.enqueue(_request(PROJECT, "a"))
    await records.enqueue(_request(PROJECT, "b", depends_on=(first.id,)))

    assert await written() == [(first.id, 1)]


async def test_batch_dispatches_only_its_claimable_rows() -> None:
    records, written = _records()
    first, _ = await records.enqueue_batch(
        (_request(PROJECT, "a"), _request(PROJECT, "b", depends_on_keys=("a",)))
    )

    assert await written() == [(first.id, 1)]


async def test_rolled_back_batch_leaves_no_outbox_rows() -> None:
    records, written = _records()
    with pytest.raises(LookupError):
        await records.enqueue_batch(
            (_request(PROJECT, "a"), _request(PROJECT, "b", depends_on_keys=("gone",)))
        )

    assert await written() == []


async def test_ack_releases_the_dependents_it_unblocks() -> None:
    records, written = _records()
    first, second = await records.enqueue_batch(
        (_request(PROJECT, "a"), _request(PROJECT, "b", depends_on_keys=("a",)))
    )
    assert await records.claim(PROJECT, owner="w1", lease=LEASE) is not None

    acked, released = await records.ack_and_release(first.id, owner="w1")

    assert acked is True
    assert [(d.job_id, d.dispatch_seq) for d in released] == [(second.id, 1)]
    assert await written() == [(first.id, 1), (second.id, 1)]


async def test_non_owner_ack_releases_nothing() -> None:
    records, written = _records()
    first, _ = await records.enqueue_batch(
        (_request(PROJECT, "a"), _request(PROJECT, "b", depends_on_keys=("a",)))
    )
    assert await records.claim(PROJECT, owner="w1", lease=LEASE) is not None

    assert await records.ack_and_release(first.id, owner="other") == (False, ())
    assert await records.ack(first.id, owner="other") is False
    assert await written() == [(first.id, 1)]


async def test_second_of_two_dependencies_releases() -> None:
    records, written = _records()
    one = await records.enqueue(_request(PROJECT, "one"))
    two = await records.enqueue(_request(PROJECT, "two"))
    both = await records.enqueue(_request(PROJECT, "both", depends_on=(one.id, two.id)))
    released = []
    for _ in range(2):
        claimed = await records.claim(PROJECT, owner="w1", lease=LEASE)
        assert claimed is not None
        released += [d.job_id for d in (await records.ack_and_release(claimed.id, owner="w1"))[1]]

    assert released == [both.id]


async def test_records_satisfy_the_job_repository_protocol() -> None:
    records, _ = _records()

    assert isinstance(records, JobRepositoryInterface)


def _named(job: JobRecord, seq: int) -> JobDispatch:
    return JobDispatch(job.id, job.project_id, seq, job.kind, job.run_after)


async def test_claim_dispatched_hits_and_leases() -> None:
    records, written = _records()
    job = await records.enqueue(_request(PROJECT, "a"))

    claimed = await records.claim_dispatched(_named(job, 1), owner="w1", lease=LEASE)

    assert claimed is not None
    assert (claimed.state, claimed.lease_owner, claimed.attempts) == (JobState.LEASED, "w1", 1)


async def test_claim_dispatched_takes_over_an_expired_lease() -> None:
    records, _ = _records()
    job = await records.enqueue(_request(PROJECT, "a"))
    await records.claim_dispatched(_named(job, 1), owner="w1", lease=-LEASE)

    taken = await records.claim_dispatched(_named(job, 1), owner="w2", lease=LEASE)

    assert taken is not None and taken.lease_owner == "w2"
    assert await records.ack(job.id, owner="w1") is False


@pytest.mark.parametrize("cause", ["generation", "project", "lease", "not_due", "deps"])
async def test_claim_dispatched_misses_each_way(cause: str) -> None:
    records, _ = _records()
    if cause == "deps":
        first = await records.enqueue(_request(PROJECT, "first"))
        job = await records.enqueue(_request(PROJECT, "a", depends_on=(first.id,)))
    else:
        later = datetime.now(UTC) + timedelta(hours=1)
        job = await records.enqueue(
            _request(PROJECT, "a", run_after=later if cause == "not_due" else None)
        )
    if cause == "lease":
        await records.claim_dispatched(_named(job, 1), owner="w1", lease=LEASE)
    seq = 2 if cause == "generation" else (0 if cause == "deps" else 1)
    named = _named(job, seq or 1)
    if cause == "project":
        named = JobDispatch(job.id, uuid4(), 1, job.kind, job.run_after)

    assert await records.claim_dispatched(named, owner="w2", lease=LEASE) is None


async def test_snapshot_reports_deps_and_lease() -> None:
    records, _ = _records()
    first = await records.enqueue(_request(PROJECT, "first"))
    blocked = await records.enqueue(_request(PROJECT, "a", depends_on=(first.id,)))
    await records.claim_dispatched(_named(first, 1), owner="w1", lease=LEASE)

    held = await records.snapshot(first.id)
    waiting = await records.snapshot(blocked.id)

    assert held is not None and waiting is not None
    assert (held.state, held.dispatch_seq, held.deps_met) == ("leased", 1, True)
    assert held.lease_expires_at is not None
    assert (waiting.dispatch_seq, waiting.deps_met) == (0, False)
    assert await records.snapshot(uuid4()) is None


async def test_snapshot_feeds_the_miss_policy() -> None:
    records, _ = _records()
    job = await records.enqueue(_request(PROJECT, "a"))
    await records.claim_dispatched(_named(job, 1), owner="w1", lease=LEASE)

    decision = DispatchMissPolicy().decide(await records.snapshot(job.id), 1, datetime.now(UTC))

    assert decision.verdict is DispatchVerdict.REDELAY
    assert DispatchMissPolicy().decide(None, 1, datetime.now(UTC)).verdict is DispatchVerdict.DROP


async def test_mark_dispatched_ignores_a_stale_generation() -> None:
    records, _ = _records()
    job = await records.enqueue(_request(PROJECT, "a"))

    assert await records.mark_dispatched(job.id, 2) is False
    assert await records.mark_dispatched(job.id, 1) is True


async def test_sweep_dispatches_the_seq_zero_race_and_takes_at_most_limit() -> None:
    records, written = _records()
    first = await records.enqueue(_request(PROJECT, "a"))
    later = await records.enqueue(_request(PROJECT, "b", depends_on=(first.id,)))
    also = await records.enqueue(_request(PROJECT, "c", depends_on=(first.id,)))
    records.store.jobs[first.id] = replace(records.store.jobs[first.id], state=JobState.SUCCEEDED)

    assert await records.sweep_lost(redispatch_after=LEASE, limit=1) == 1
    assert await records.sweep_lost(redispatch_after=LEASE, limit=10) == 1
    assert {job for job, _ in await written()} == {first.id, later.id, also.id}


async def test_sweep_duplicates_an_old_dispatch_once() -> None:
    records, written = _records()
    job = await records.enqueue(_request(PROJECT, "a"))

    assert await records.sweep_lost(redispatch_after=LEASE, limit=10) == 0
    await records.mark_dispatched(job.id, 1)
    assert await records.sweep_lost(redispatch_after=-LEASE, limit=10) == 1
    assert await records.sweep_lost(redispatch_after=LEASE, limit=10) == 0

    assert await written() == [(job.id, 1), (job.id, 1)]
    assert records.writer.keys[-1].startswith(f"dispatch:{job.id}:1:sweep:")


async def test_park_dead_letter_parks_only_a_claimable_row() -> None:
    records, _ = _records()
    job = await records.enqueue(_request(PROJECT, "a"))

    assert await records.park_dead_letter(_named(job, 2), delivery_limit=20) is False
    await records.claim_dispatched(_named(job, 1), owner="w1", lease=LEASE)
    assert await records.park_dead_letter(_named(job, 1), delivery_limit=20) is False
    records.store.jobs[job.id] = replace(
        records.store.jobs[job.id], lease_expires_at=datetime.now(UTC) - LEASE
    )
    assert await records.park_dead_letter(_named(job, 1), delivery_limit=20) is True
    assert await records.park_dead_letter(_named(job, 1), delivery_limit=20) is False

    parked = records.store.jobs[job.id]
    assert (parked.state, parked.attempts) == (JobState.AWAITING_HUMAN, 0)
    assert [g.kind for g in records.store.gates.values()] == ["delivery_exhausted"]


async def _claimed(records, project_id: UUID, subject: str = "a", **overrides: object) -> JobRecord:  # type: ignore[no-untyped-def]
    job = await records.enqueue(_request(project_id, subject, **overrides))
    claimed = await records.claim_dispatched(
        JobDispatch(job.id, project_id, 1, job.kind, job.run_after), owner="w1", lease=LEASE
    )
    assert claimed is not None
    return claimed


def _expire(records: FakeDispatchingJobRecords, job_id: UUID) -> None:
    records.expire_lease(job_id)


async def test_nack_with_attempts_left_redispatches_at_run_after() -> None:
    records, written = _records()
    job = await _claimed(records, PROJECT, max_attempts=3)
    await records.mark_dispatched(job.id, 1)

    assert await records.nack(job.id, owner="w1", error={"reason": "boom"}) is True

    row = records.store.jobs[job.id]
    assert (row.state, records.dispatched_at[job.id]) == (JobState.READY, None)
    assert records.writer.written[-1].dispatch_seq == 2
    assert records.writer.written[-1].not_before == row.run_after


async def test_nack_at_the_last_attempt_fails_without_dispatch() -> None:
    records, written = _records()
    job = await _claimed(records, PROJECT, max_attempts=1)

    assert await records.nack(job.id, owner="w1", error={"reason": "boom"}) is True

    assert records.store.jobs[job.id].state is JobState.FAILED
    assert await written() == [(job.id, 1)]


async def test_defer_redispatches_at_retry_at() -> None:
    records, written = _records()
    job = await _claimed(records, PROJECT)
    retry_at = datetime.now(UTC) + timedelta(hours=1)

    assert await records.defer(job.id, owner="w1", retry_at=retry_at, error={"r": "c"}) is True

    assert await written() == [(job.id, 1), (job.id, 2)]
    assert records.writer.written[-1].not_before == retry_at


async def test_reap_redispatches_and_still_parks_exhausted() -> None:
    records, written = _records()
    assert await records.reap() == 0
    a = await _claimed(records, PROJECT, "a", max_attempts=3)
    b = await _claimed(records, PROJECT, "b", max_attempts=1)
    _expire(records, a.id)
    _expire(records, b.id)

    assert await records.reap() == 2

    assert await written() == [(a.id, 1), (b.id, 1), (a.id, 2)]
    assert records.store.jobs[b.id].state is JobState.AWAITING_HUMAN


async def test_a_reaped_undispatched_row_gets_no_dispatch() -> None:
    records, written = _records()
    job = await records.enqueue(_request(PROJECT, "a"))
    records.dispatch_seq.clear()
    records.lease(job.id, owner="w1", lease=LEASE)
    _expire(records, job.id)

    assert await records.reap() == 1

    assert await written() == [(job.id, 1)]


async def test_a_refused_settle_writes_no_dispatch() -> None:
    records, written = _records()
    job = await _claimed(records, PROJECT)
    error = {"r": "x"}

    assert await records.nack(job.id, owner="w2", error=error) is False
    assert await records.defer(job.id, owner="w2", retry_at=job.run_after, error=error) is False

    assert records.store.jobs[job.id].state is JobState.LEASED
    assert await written() == [(job.id, 1)]


async def test_stale_owner_ack_after_reap_is_refused() -> None:
    records, written = _records()
    job = await _claimed(records, PROJECT)
    _expire(records, job.id)
    await records.reap()
    sent = records.writer.written[-1]
    assert await records.claim_dispatched(sent, owner="w2", lease=LEASE) is not None

    assert await records.ack(job.id, owner="w1") is False
    assert await records.ack(job.id, owner="w2") is True


def _ledgered() -> tuple[FakeDispatchingJobRecords, InMemoryQueueStore]:
    store = InMemoryQueueStore()
    return FakeDispatchingJobRecords(store=store), store


def _job_events(store: InMemoryQueueStore) -> list[tuple[str, UUID | None]]:
    return [(e.kind.value, e.job_id) for e in store.ledger.events]


async def test_a_claimable_enqueue_ledgers_its_dispatch_after_the_enqueue() -> None:
    records, store = _ledgered()
    job = await records.enqueue(_request(PROJECT, "a"))

    assert _job_events(store) == [("JobEnqueued", job.id), ("JobDispatched", job.id)]


async def test_a_replayed_enqueue_ledgers_no_second_dispatch() -> None:
    records, store = _ledgered()
    await records.enqueue(_request(PROJECT, "a"))
    before = _job_events(store)

    await records.enqueue(_request(PROJECT, "a"))

    assert _job_events(store) == before


async def test_an_ack_ledgers_the_released_dependents_dispatch() -> None:
    records, store = _ledgered()
    first = await records.enqueue(_request(PROJECT, "a"))
    second = await records.enqueue(_request(PROJECT, "b", depends_on=(first.id,)))
    records.lease(first.id, owner="w1", lease=timedelta(seconds=30))

    assert await records.ack(first.id, owner="w1")

    assert _job_events(store)[-2:] == [
        ("JobSucceeded", first.id),
        ("JobDispatched", second.id),
    ]


async def test_a_duplicate_dispatch_key_ledgers_nothing() -> None:
    records, store = _ledgered()
    job = await records.enqueue(_request(PROJECT, "a"))
    before = _job_events(store)
    again = JobDispatch(job.id, job.project_id, 1, job.kind, job.run_after)

    assert await records.writer.write(None, again) is False
    assert _job_events(store) == before


def _payloads(store: InMemoryQueueStore, kind: str) -> list[dict[str, object]]:
    return [dict(e.payload) for e in store.ledger.events if e.kind.value == kind]


async def test_a_dispatched_claim_ledgers_its_generation() -> None:
    records, store = _ledgered()

    await _claimed(records, PROJECT)

    [payload] = _payloads(store, "JobClaimed")
    assert (payload["dispatch_seq"], payload["owner"]) == (1, "w1")


async def test_a_missed_dispatched_claim_ledgers_nothing() -> None:
    records, store = _ledgered()
    job = await records.enqueue(_request(PROJECT, "a"))

    assert await records.claim_dispatched(_named(job, 2), owner="w1", lease=LEASE) is None

    assert _payloads(store, "JobClaimed") == []


async def test_ack_and_release_ledgers_the_completion_before_the_releases() -> None:
    records, store = _ledgered()
    first = await _claimed(records, PROJECT, "a")
    second = await records.enqueue(_request(PROJECT, "b", depends_on=(first.id,)))

    ok, _ = await records.ack_and_release(first.id, owner="w1")

    assert ok
    assert _job_events(store)[-2:] == [("JobSucceeded", first.id), ("JobDispatched", second.id)]


async def test_a_non_owner_ack_and_release_ledgers_nothing() -> None:
    records, store = _ledgered()
    job = await _claimed(records, PROJECT)
    before = _job_events(store)

    assert await records.ack_and_release(job.id, owner="w2") == (False, ())

    assert _job_events(store) == before


async def test_a_dead_letter_park_ledgers_job_parked() -> None:
    records, store = _ledgered()
    job = await records.enqueue(_request(PROJECT, "a"))

    assert await records.park_dead_letter(_named(job, 1), delivery_limit=20) is True

    [payload] = _payloads(store, "JobParked")
    assert (payload["reason"], payload["owner"], payload["state"]) == (
        "dead_lettered",
        None,
        "awaiting_human",
    )
    assert len(store.gates) == 1


async def test_a_stale_dead_letter_park_ledgers_nothing() -> None:
    records, store = _ledgered()
    job = await records.enqueue(_request(PROJECT, "a"))

    assert await records.park_dead_letter(_named(job, 2), delivery_limit=20) is False

    assert _payloads(store, "JobParked") == []
    assert store.gates == {}


async def test_a_retryable_nack_ledgers_the_failure_then_the_redispatch() -> None:
    records, store = _ledgered()
    job = await _claimed(records, PROJECT, max_attempts=3)

    assert await records.nack(job.id, owner="w1", error={"reason": "x"})

    assert _job_events(store)[-2:] == [("JobAttemptFailed", job.id), ("JobDispatched", job.id)]
    [failed] = _payloads(store, "JobAttemptFailed")
    assert failed["final"] is False
    assert [e["dispatch_seq"] for e in _payloads(store, "JobDispatched")] == [1, 2]


async def test_a_final_nack_ledgers_the_failure_and_no_dispatch() -> None:
    records, store = _ledgered()
    job = await _claimed(records, PROJECT, max_attempts=1)

    assert await records.nack(job.id, owner="w1", error={"reason": "x"})

    assert _job_events(store)[-1] == ("JobAttemptFailed", job.id)
    [failed] = _payloads(store, "JobAttemptFailed")
    assert failed["final"] is True
    assert len(_payloads(store, "JobDispatched")) == 1


async def test_a_stale_nack_ledgers_nothing() -> None:
    records, store = _ledgered()
    job = await _claimed(records, PROJECT)
    before = _job_events(store)

    assert await records.nack(job.id, owner="w2", error={"reason": "x"}) is False

    assert _job_events(store) == before


async def test_a_defer_ledgers_the_defer_then_the_redispatch_at_retry_at() -> None:
    records, store = _ledgered()
    job = await _claimed(records, PROJECT)
    retry_at = datetime.now(UTC) + timedelta(hours=1)

    assert await records.defer(job.id, owner="w1", retry_at=retry_at, error={"reason": "x"})

    assert _job_events(store)[-2:] == [("JobDeferred", job.id), ("JobDispatched", job.id)]
    [deferred] = _payloads(store, "JobDeferred")
    dispatched = _payloads(store, "JobDispatched")[-1]
    assert deferred["retry_at"] == dispatched["not_before"] == retry_at.isoformat()


async def test_a_reap_ledgers_each_expired_owner_before_its_redispatch() -> None:
    records, store = _ledgered()
    retryable = await _claimed(records, PROJECT, "a", max_attempts=3)
    exhausted = await _claimed(records, PROJECT, "b", max_attempts=1)
    _expire(records, retryable.id)
    _expire(records, exhausted.id)

    assert await records.reap() == 2

    assert _job_events(store)[-3:] == [
        ("JobLeaseExpired", retryable.id),
        ("JobDispatched", retryable.id),
        ("JobLeaseExpired", exhausted.id),
    ]
    assert [e["expired_owner"] for e in _payloads(store, "JobLeaseExpired")] == ["w1", "w1"]


async def test_a_reap_with_nothing_expired_ledgers_nothing() -> None:
    records, store = _ledgered()
    await _claimed(records, PROJECT)
    before = _job_events(store)

    assert await records.reap() == 0

    assert _job_events(store) == before
