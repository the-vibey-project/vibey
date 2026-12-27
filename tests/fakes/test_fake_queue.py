# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What only the queue and gate fakes can show (#403): wake-ups, the clock, the backoff.

The behaviour they share with PostgreSQL is held by `tests/contracts/`.
"""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest

from tests.fakes.queue import (
    FakeHumanGateRepository,
    FakeJobRepository,
    InMemoryQueueStore,
    make_job,
)
from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.human_gate_request import HumanGateRequest
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.gate_already_answered import GateAlreadyAnswered
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.unrecognized_phase import UnrecognizedPhase
from vibey.domain.engine.services.job import Job

_T0 = datetime(2026, 1, 1, tzinfo=UTC)
_LEASE = timedelta(minutes=5)


class _FrozenClock:
    def __init__(self) -> None:
        self.at = _T0

    def now(self) -> datetime:
        return self.at

    def advance(self, by: timedelta) -> None:
        self.at += by


class _Queue:
    """Both fakes over one store, as the two repositories share one database."""

    def __init__(self, jitter: float = 0.5) -> None:
        self.clock = _FrozenClock()
        self.woken: list[object] = []
        self.store = InMemoryQueueStore(
            clock=self.clock, jitter=lambda: jitter, on_ready=self.woken.append
        )
        self.jobs = FakeJobRepository(store=self.store)
        self.gates = FakeHumanGateRepository(store=self.store)
        self.project = uuid4()

    def request(self, key: str = "k", **over: object) -> EnqueueRequest:
        fields: dict[str, object] = {
            "project_id": self.project,
            "cycle": 1,
            "phase": Phase.BUILD,
            "kind": "build.implement",
            "work_item_id": None,
            "payload": {},
            "requirement": {},
            "idempotency_key": key,
            "max_attempts": 3,
        }
        return EnqueueRequest(**(fields | over))  # type: ignore[arg-type]

    async def claim(self) -> object:
        return await self.jobs.claim(self.project, owner="w", lease=_LEASE)


def _ask(kind: str = "question") -> HumanGateRequest:
    return HumanGateRequest(kind=kind, prompt="?", options=(), default_answer=None, timeout_at=None)


async def test_enqueue_is_idempotent() -> None:
    q = _Queue()

    first = await q.jobs.enqueue(q.request())
    again = await q.jobs.enqueue(q.request())

    assert again == first
    assert list(q.store.jobs) == [first.id]
    assert first.created_at == _T0 and first.run_after == _T0
    # NOTIFY is sent by the insert, so a replay announces nothing.
    assert q.store.notified == q.woken == [q.project]


async def test_a_batch_announces_each_project_once() -> None:
    q = _Queue()

    await q.jobs.enqueue_batch([q.request("a"), q.request("b")])

    assert q.store.notified == [q.project]


async def test_claim_skips_a_job_whose_run_after_is_in_the_future() -> None:
    q = _Queue()
    await q.jobs.enqueue(q.request(run_after=_T0 + timedelta(minutes=1)))

    assert await q.claim() is None
    q.clock.advance(timedelta(minutes=1))
    assert await q.claim() is not None


async def test_nack_reschedules_with_bounded_backoff() -> None:
    q = _Queue(jitter=0.5)
    job = await q.jobs.enqueue(q.request(max_attempts=20))
    await q.claim()
    q.clock.advance(timedelta(seconds=1))

    await q.jobs.nack(job.id, owner="w", error={"why": "x"})

    nacked = await q.jobs.get(job.id)
    assert nacked is not None
    assert nacked.run_after == q.clock.at + timedelta(seconds=4) * 0.5
    assert nacked.updated_at == q.clock.at

    late = make_job(q.project, state=JobState.LEASED, attempts=12, max_attempts=20)
    q.store.jobs[late.id] = replace(late, lease_owner="w")
    await q.jobs.nack(late.id, owner="w", error={})
    capped = await q.jobs.get(late.id)
    assert capped is not None and capped.run_after == q.clock.at + timedelta(minutes=15) * 0.5


async def test_defer_refuses_a_job_that_is_not_leased() -> None:
    q = _Queue()
    job = await q.jobs.enqueue(q.request())
    await q.claim()
    await q.jobs.park(job.id, owner="w")
    # A parked job holds no lease; only a stale record could still name an owner.
    q.store.jobs[job.id] = replace(q.store.jobs[job.id], lease_owner="w")

    assert not await q.jobs.defer(job.id, owner="w", retry_at=_T0, error={})


async def test_reap_reclaims_expired_leases_and_counts_them() -> None:
    q = _Queue()
    job = await q.jobs.enqueue(q.request())
    await q.claim()
    q.woken.clear()

    assert await q.jobs.reap() == 0
    q.clock.advance(_LEASE + timedelta(seconds=1))
    assert await q.jobs.reap() == 1

    reaped = await q.jobs.get(job.id)
    assert reaped is not None and (reaped.state, reaped.lease_owner) == (JobState.READY, None)
    # The PostgreSQL reaper sends no NOTIFY, so nobody is woken here either.
    assert q.woken == []


async def test_answer_re_readies_the_parked_job_and_announces_it() -> None:
    q = _Queue()
    job = await q.jobs.enqueue(q.request())
    await q.claim()
    await q.jobs.park(job.id, owner="w")
    gate = await q.gates.raise_gate(q.project, job.id, _ask())
    q.store.notified.clear()
    q.woken.clear()
    q.clock.advance(timedelta(hours=1))

    await q.gates.answer(gate.gate_id, answer={"choice": "go"}, answered_by="op")

    ready = await q.jobs.get(job.id)
    assert ready is not None
    assert (ready.state, ready.run_after) == (JobState.READY, q.clock.at)
    assert q.store.notified == q.woken == [q.project]


async def test_abandoning_a_defect_cancels_the_job_and_wakes_nobody() -> None:
    q = _Queue()
    job = await q.jobs.enqueue(q.request())
    await q.claim()
    await q.jobs.park(job.id, owner="w")
    gate = await q.gates.raise_gate(q.project, job.id, _ask(Job.DEFECT_GATE_KIND))
    q.woken.clear()

    await q.gates.answer(gate.gate_id, answer={"choice": "abandon"}, answered_by="op")

    cancelled = await q.jobs.get(job.id)
    assert cancelled is not None and cancelled.state is JobState.CANCELLED
    assert q.woken == []


async def test_abandoning_a_defect_announces_nothing_even_when_the_job_is_not_parked() -> None:
    q = _Queue()
    job = await q.jobs.enqueue(q.request())
    gate = await q.gates.raise_gate(q.project, job.id, _ask(Job.DEFECT_GATE_KIND))
    q.woken.clear()

    await q.gates.answer(gate.gate_id, answer={"choice": "abandon"}, answered_by="op")

    untouched = await q.jobs.get(job.id)
    assert untouched is not None and untouched.state is JobState.READY
    assert q.woken == []


def _of(q: _Queue, kind: EventKind) -> list[LedgerEvent]:
    return [e for e in q.store.ledger.events if e.kind is kind]


async def test_enqueue_ledgers_one_job_enqueued_and_a_replay_ledgers_none() -> None:
    q = _Queue()

    first = await q.jobs.enqueue(q.request())
    await q.jobs.enqueue(q.request())

    (event,) = _of(q, EventKind.JOB_ENQUEUED)
    assert (event.job_id, event.payload["depends_on"]) == (first.id, [])


async def test_a_rolled_back_batch_ledgers_nothing() -> None:
    q = _Queue()

    with pytest.raises(LookupError):
        await q.jobs.enqueue_batch(
            [q.request("a"), q.request("b"), q.request("c", depends_on_keys=("nowhere",))]
        )

    assert q.store.ledger.events == ()


async def test_a_batch_enqueue_ledgers_one_event_per_new_job_in_request_order() -> None:
    q = _Queue()
    await q.jobs.enqueue(q.request("a"))

    records = await q.jobs.enqueue_batch(
        [q.request("a"), q.request("b"), q.request("c", depends_on_keys=("b",))]
    )

    events = _of(q, EventKind.JOB_ENQUEUED)
    assert [e.job_id for e in events[1:]] == [records[1].id, records[2].id]
    assert events[2].payload["depends_on"] == [str(records[1].id)]


async def test_claim_ledgers_job_claimed_with_owner_and_attempt() -> None:
    q = _Queue()
    job = await q.jobs.enqueue(q.request())

    await q.claim()

    (event,) = _of(q, EventKind.JOB_CLAIMED)
    assert (event.job_id, event.payload["owner"], event.payload["attempts"]) == (job.id, "w", 1)


async def test_ack_ledgers_job_succeeded_once() -> None:
    q = _Queue()
    job = await q.jobs.enqueue(q.request())
    await q.claim()

    assert await q.jobs.ack(job.id, owner="w") is True
    assert await q.jobs.ack(job.id, owner="w") is False

    (event,) = _of(q, EventKind.JOB_SUCCEEDED)
    assert event.payload["owner"] == "w"


async def test_a_stale_owner_ack_ledgers_nothing() -> None:
    q = _Queue()
    job = await q.jobs.enqueue(q.request())
    await q.claim()

    assert await q.jobs.ack(job.id, owner="other") is False

    assert _of(q, EventKind.JOB_SUCCEEDED) == []
    assert q.store.jobs[job.id].state is JobState.LEASED


async def test_a_failed_append_rolls_the_claim_back() -> None:
    q = _Queue()
    job = await q.jobs.enqueue(q.request())
    q.store.ledger.fail_next_append(RuntimeError("x"))

    with pytest.raises(RuntimeError):
        await q.claim()

    assert q.store.jobs[job.id] == job


async def _leased(q: _Queue) -> JobRecord:
    await q.jobs.enqueue(q.request())
    job = await q.jobs.claim(q.project, owner="w1", lease=_LEASE)
    assert job is not None
    return job


ERROR: dict[str, object] = {"class": "Boom", "detail": "it broke"}


async def test_a_heartbeat_ledgers_one_renewal_dated_at_the_renewal() -> None:
    q = _Queue()
    job = await _leased(q)

    assert await q.jobs.heartbeat(job.id, owner="w1", lease=_LEASE)

    (event,) = _of(q, EventKind.JOB_LEASE_RENEWED)
    after = await q.jobs.get(job.id)
    assert after is not None and after.lease_expires_at is not None
    assert event.produced_at == after.lease_expires_at - _LEASE


async def test_a_refused_heartbeat_ledgers_nothing() -> None:
    q = _Queue()
    job = await _leased(q)

    assert not await q.jobs.heartbeat(job.id, owner="other", lease=_LEASE)

    assert _of(q, EventKind.JOB_LEASE_RENEWED) == []


async def test_a_nack_below_the_bound_ledgers_a_retryable_failure() -> None:
    q = _Queue()
    job = await _leased(q)

    assert await q.jobs.nack(job.id, owner="w1", error=ERROR)

    (event,) = _of(q, EventKind.JOB_ATTEMPT_FAILED)
    assert (event.payload["final"], event.payload["state"]) == (False, "ready")
    assert event.payload["error"] == ERROR


async def test_a_nack_at_the_bound_ledgers_a_final_failure() -> None:
    q = _Queue()
    await q.jobs.enqueue(replace(q.request(), max_attempts=1))
    job = await q.jobs.claim(q.project, owner="w1", lease=_LEASE)
    assert job is not None

    assert await q.jobs.nack(job.id, owner="w1", error=ERROR)

    (event,) = _of(q, EventKind.JOB_ATTEMPT_FAILED)
    assert (event.payload["final"], event.payload["state"]) == (True, "failed")


async def test_a_replayed_nack_ledgers_nothing() -> None:
    q = _Queue()
    job = await _leased(q)

    assert await q.jobs.nack(job.id, owner="w1", error=ERROR)
    assert not await q.jobs.nack(job.id, owner="w1", error=ERROR)

    assert len(_of(q, EventKind.JOB_ATTEMPT_FAILED)) == 1


async def test_a_defer_ledgers_its_retry_time_and_error() -> None:
    q = _Queue()
    job = await _leased(q)
    retry_at = job.run_after + timedelta(hours=1)

    assert await q.jobs.defer(job.id, owner="w1", retry_at=retry_at, error=ERROR)
    assert not await q.jobs.defer(job.id, owner="w1", retry_at=retry_at, error=ERROR)

    (event,) = _of(q, EventKind.JOB_DEFERRED)
    assert event.payload["retry_at"] == retry_at.isoformat()
    assert event.payload["error"] == ERROR


async def test_a_park_ledgers_job_parked() -> None:
    q = _Queue()
    job = await _leased(q)

    assert await q.jobs.park(job.id, owner="w1")
    assert not await q.jobs.park(job.id, owner="w1")

    (event,) = _of(q, EventKind.JOB_PARKED)
    assert event.payload["state"] == "awaiting_human"


async def test_a_widening_grant_ledgers_and_a_narrowing_one_does_not() -> None:
    q = _Queue()
    job = await _leased(q)

    assert await q.jobs.grant_attempts(job.id, owner="w1", max_attempts=job.max_attempts + 1)
    assert not await q.jobs.grant_attempts(job.id, owner="w1", max_attempts=1)

    (event,) = _of(q, EventKind.JOB_ATTEMPTS_GRANTED)
    assert event.payload["max_attempts"] == job.max_attempts + 1


async def test_reap_ledgers_who_held_each_expired_lease() -> None:
    q = _Queue()
    job = await _leased(q)
    q.clock.advance(_LEASE * 2)

    assert await q.jobs.reap() == 1

    (event,) = _of(q, EventKind.JOB_LEASE_EXPIRED)
    assert event.job_id == job.id
    assert job.lease_expires_at is not None
    assert event.payload["expired_owner"] == "w1"
    assert event.payload["expired_at"] == job.lease_expires_at.isoformat()


async def test_reap_ledgers_a_parked_and_a_readied_job_with_their_states() -> None:
    q = _Queue()
    await q.jobs.enqueue(q.request("spent", max_attempts=1))
    await q.jobs.enqueue(q.request("fresh"))
    for owner in ("w1", "w2"):
        assert await q.jobs.claim(q.project, owner=owner, lease=_LEASE) is not None
    q.clock.advance(_LEASE * 2)

    assert await q.jobs.reap() == 2

    states = sorted(str(e.payload["state"]) for e in _of(q, EventKind.JOB_LEASE_EXPIRED))
    assert states == ["awaiting_human", "ready"]


async def test_reap_with_nothing_expired_ledgers_nothing() -> None:
    q = _Queue()

    assert await q.jobs.reap() == 0

    assert _of(q, EventKind.JOB_LEASE_EXPIRED) == []


async def test_a_live_lease_is_neither_reaped_nor_ledgered() -> None:
    q = _Queue()
    await _leased(q)

    assert await q.jobs.reap() == 0

    assert _of(q, EventKind.JOB_LEASE_EXPIRED) == []


async def test_reap_leaves_a_job_in_an_unknown_phase_for_a_newer_worker() -> None:
    q = _Queue()
    job = replace(
        make_job(q.project, state=JobState.LEASED),
        phase=UnrecognizedPhase("hyperdrive"),
        lease_owner="newer",
        lease_expires_at=_T0 - _LEASE,
    )
    jobs = FakeJobRepository([job], store=q.store)

    assert await jobs.reap() == 0

    assert await jobs.get(job.id) == job
    assert _of(q, EventKind.JOB_LEASE_EXPIRED) == []


async def _parked_gate(q: _Queue) -> tuple[JobRecord, UUID]:
    job = await _leased(q)
    assert await q.jobs.park(job.id, owner="w1")
    gate = await q.gates.raise_gate(q.project, job.id, _ask("approval"))
    return job, gate.gate_id


async def test_answering_a_parked_jobs_gate_ledgers_job_released() -> None:
    q = _Queue()
    job, gate_id = await _parked_gate(q)

    await q.gates.answer(gate_id, answer={"choice": "accept"}, answered_by="op")

    (event,) = _of(q, EventKind.JOB_RELEASED)
    assert event.job_id == job.id
    assert event.payload["gate_id"] == str(gate_id)
    assert (event.payload["gate_kind"], event.payload["answered_by"]) == ("approval", "op")


async def test_a_second_answer_ledgers_nothing_more() -> None:
    q = _Queue()
    _, gate_id = await _parked_gate(q)
    await q.gates.answer(gate_id, answer={"choice": "accept"}, answered_by="op")

    with pytest.raises(GateAlreadyAnswered):
        await q.gates.answer(gate_id, answer={"choice": "accept"}, answered_by="op")

    assert len(_of(q, EventKind.JOB_RELEASED)) == 1


async def test_a_gate_without_a_parked_job_ledgers_nothing() -> None:
    q = _Queue()
    gate = await q.gates.raise_gate(q.project, None, _ask("approval"))

    await q.gates.answer(gate.gate_id, answer={"choice": "accept"}, answered_by="op")

    assert _of(q, EventKind.JOB_RELEASED) == []


async def test_a_failed_append_leaves_the_gate_unanswered_and_the_job_parked() -> None:
    q = _Queue()
    job, gate_id = await _parked_gate(q)
    q.store.ledger.fail_next_append(RuntimeError("ledger down"))

    with pytest.raises(RuntimeError):
        await q.gates.answer(gate_id, answer={"choice": "accept"}, answered_by="op")

    gate = await q.gates.get(gate_id)
    parked = await q.jobs.get(job.id)
    assert gate is not None and gate.answered_at is None
    assert parked is not None and parked.state is JobState.AWAITING_HUMAN
