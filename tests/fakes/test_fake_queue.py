# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The queue and gate fakes behave as PostgreSQL does (#403).

Each name mirrors the PostgreSQL test it shadows in `tests/infrastructure/db/`.
"""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from tests.fakes.queue import (
    FakeHumanGateRepository,
    FakeJobRepository,
    InMemoryQueueStore,
    make_job,
)
from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.human_gate_request import HumanGateRequest
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.unknown_gate import UnknownGate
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


async def test_enqueue_batch_rolls_back_when_a_key_names_no_job() -> None:
    q = _Queue()

    with pytest.raises(LookupError):
        await q.jobs.enqueue_batch([q.request("a"), q.request("b", depends_on_keys=("nothing",))])

    assert q.store.jobs == {} and q.store.dependencies == {} and q.woken == []


async def test_claim_leases_the_highest_priority_ready_job() -> None:
    q = _Queue()
    low = make_job(q.project, run_after=_T0)
    high = make_job(q.project, run_after=_T0, priority=5)
    q.store.jobs.update({low.id: low, high.id: high})

    claimed = await q.claim()

    assert claimed is not None
    assert (claimed.id, claimed.state, claimed.attempts) == (high.id, JobState.LEASED, 1)
    assert claimed.lease_expires_at == _T0 + _LEASE


async def test_claim_skips_a_job_whose_run_after_is_in_the_future() -> None:
    q = _Queue()
    await q.jobs.enqueue(q.request(run_after=_T0 + timedelta(minutes=1)))

    assert await q.claim() is None
    q.clock.advance(timedelta(minutes=1))
    assert await q.claim() is not None


async def test_dependency_gating_blocks_claim_until_dependency_succeeds() -> None:
    q = _Queue()
    first = await q.jobs.enqueue(q.request("a"))
    second = await q.jobs.enqueue(q.request("b", depends_on_keys=("a",)))
    claimed = await q.claim()

    assert claimed is not None and claimed.id == first.id
    assert await q.claim() is None
    await q.jobs.ack(first.id, owner="w")
    after = await q.claim()
    assert after is not None and after.id == second.id


async def test_heartbeat_fails_for_wrong_owner_or_unleased_job() -> None:
    q = _Queue()
    job = await q.jobs.enqueue(q.request())

    assert not await q.jobs.heartbeat(job.id, owner="w", lease=_LEASE)
    await q.claim()
    assert not await q.jobs.heartbeat(job.id, owner="other", lease=_LEASE)
    q.clock.advance(timedelta(minutes=1))
    assert await q.jobs.heartbeat(job.id, owner="w", lease=_LEASE)
    renewed = await q.jobs.get(job.id)
    assert renewed is not None and renewed.lease_expires_at == q.clock.at + _LEASE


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


async def test_nack_marks_failed_once_max_attempts_reached() -> None:
    q = _Queue()
    job = await q.jobs.enqueue(q.request(max_attempts=1))
    await q.claim()

    await q.jobs.nack(job.id, owner="w", error={})

    failed = await q.jobs.get(job.id)
    assert failed is not None and failed.state is JobState.FAILED


async def test_grant_attempts_never_narrows_the_bound() -> None:
    q = _Queue()
    job = await q.jobs.enqueue(q.request(max_attempts=3))
    await q.claim()

    assert not await q.jobs.grant_attempts(job.id, owner="w", max_attempts=3)
    assert await q.jobs.grant_attempts(job.id, owner="w", max_attempts=4)


async def test_defer_capacity_releases_lease_without_consuming_attempt() -> None:
    q = _Queue()
    job = await q.jobs.enqueue(q.request())
    await q.claim()
    later = _T0 + timedelta(hours=1)

    assert await q.jobs.defer(job.id, owner="w", retry_at=later, error={})
    deferred = await q.jobs.get(job.id)
    assert deferred is not None
    assert (deferred.state, deferred.attempts, deferred.run_after) == (JobState.READY, 0, later)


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


async def test_queue_depth_returns_all_zeros_for_empty_project() -> None:
    q = _Queue()

    assert await q.jobs.queue_depth(q.project) == {state: 0 for state in JobState}


async def test_list_for_cycle_scopes_by_project_cycle_and_kind_oldest_first() -> None:
    q = _Queue()
    q.clock.advance(timedelta(minutes=1))
    newer = await q.jobs.enqueue(q.request("new"))
    q.clock.advance(-timedelta(minutes=1))
    older = await q.jobs.enqueue(q.request("old"))
    await q.jobs.enqueue(q.request("other-cycle", cycle=2))
    await q.jobs.enqueue(q.request("other-kind", kind="design.ask"))

    listed = await q.jobs.list_for_cycle(q.project, cycle=1, kind="build.implement")

    assert [j.id for j in listed] == [older.id, newer.id]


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


async def test_answer_unknown_gate_raises_lookup_error() -> None:
    with pytest.raises(UnknownGate):
        await FakeHumanGateRepository().answer(uuid4(), answer={}, answered_by="op")


async def test_gate_get_open_and_latest_ordering() -> None:
    q = _Queue()
    job = uuid4()
    q.clock.advance(timedelta(minutes=1))
    newer = await q.gates.raise_gate(q.project, job, _ask())
    q.clock.advance(-timedelta(minutes=1))
    older = await q.gates.raise_gate(q.project, job, _ask())

    assert await q.gates.get(newer.gate_id) == newer
    assert await q.gates.get(uuid4()) is None
    assert await q.gates.open_for_project(q.project) == (older, newer)
    assert await q.gates.latest_for_job(job) == newer
    assert q.gates.raised == [older, newer]


async def test_abandoning_a_defect_announces_nothing_even_when_the_job_is_not_parked() -> None:
    q = _Queue()
    job = await q.jobs.enqueue(q.request())
    gate = await q.gates.raise_gate(q.project, job.id, _ask(Job.DEFECT_GATE_KIND))
    q.woken.clear()

    await q.gates.answer(gate.gate_id, answer={"choice": "abandon"}, answered_by="op")

    untouched = await q.jobs.get(job.id)
    assert untouched is not None and untouched.state is JobState.READY
    assert q.woken == []
