# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""In-memory fakes for the queue and its gates, behaving as the PostgreSQL repositories do.

The two repositories share one database; the two fakes share one `InMemoryQueueStore`. What
SQL reads as `now()` is the store's clock, and what SQL announces with `NOTIFY
vibey_job_ready` is the store's `notified` list and `on_ready` hook."""

import asyncio
import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from tests.fakes.ledger_repository import InMemoryLedgerRepository
from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.gate_answer_outcome import GateAnswerOutcome
from vibey.application.engine.contracts.human_gate_record import HumanGateRecord
from vibey.application.engine.contracts.human_gate_request import HumanGateRequest
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.queue import Queue
from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.job_handler_interface import (
    JobHandlerInterface,
)
from vibey.application.engine.services.interfaces.job_ready_notifier_interface import (
    JobReadyNotifierInterface,
)
from vibey.application.engine.services.queue_reaper import QueueReaper
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.gate_already_answered import GateAlreadyAnswered
from vibey.domain.engine.models.held_work import HeldWork
from vibey.domain.engine.models.holder_state import HolderState
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.reap_thresholds import ReapThresholds
from vibey.domain.engine.models.unknown_gate import UnknownGate
from vibey.domain.engine.services.claim_order import ClaimOrder
from vibey.domain.engine.services.defect import Defect
from vibey.domain.engine.services.job import Job, StoredJobState
from vibey.domain.engine.services.queue_reap import QueueReap
from vibey.infrastructure.engine.repositories.interfaces.job_event_draft_builder_interface import (
    JobEventDraftBuilderInterface,
)
from vibey.infrastructure.engine.repositories.job_event_draft_builder import JobEventDraftBuilder

if TYPE_CHECKING:
    from tests.fakes.dispatch_records import FakeDispatchingJobRecords


class InMemoryJobReadyNotifier:
    """`LISTEN vibey_job_ready` with no connection (implements `JobReadyNotifierInterface`).

    As with `LISTEN`, a notification nobody is waiting for is dropped, not kept."""

    def __init__(self) -> None:
        self._waiters: list[tuple[UUID | None, asyncio.Future[None]]] = []
        self.missed = 0

    async def wait_for_job_ready(self, project_id: UUID | None, *, timeout: timedelta) -> bool:
        """True when notified, False on timeout. `None` waits for any project's."""
        waiter = (project_id, asyncio.get_running_loop().create_future())
        self._waiters.append(waiter)
        try:
            await asyncio.wait_for(waiter[1], timeout.total_seconds())
        except TimeoutError:
            return False
        finally:
            self._waiters.remove(waiter)
        return True

    def notify(self, project_id: UUID) -> int:
        """Wake whoever waits on this project, and say how many that was."""
        woken = [f for wanted, f in self._waiters if wanted in (None, project_id) and not f.done()]
        for future in woken:
            future.set_result(None)
        if not woken:
            self.missed += 1
        return len(woken)


class ScriptedJobHandler:
    """Returns its outcomes in order, then repeats the last (implements `JobHandlerInterface`)."""

    def __init__(self, first: Queue.Outcome, *rest: Queue.Outcome) -> None:
        self._outcomes = [first, *rest]
        self.handled: list[JobRecord] = []

    async def handle(self, job: JobRecord) -> Queue.Outcome:
        self.handled.append(job)
        return self._outcomes[min(len(self.handled), len(self._outcomes)) - 1]


class FakeJobHandlerFactory:
    """A handler per job kind, or the default (implements `JobHandlerFactoryInterface`)."""

    def __init__(
        self,
        handlers: Mapping[str, JobHandlerInterface],
        *,
        default: JobHandlerInterface | None = None,
    ) -> None:
        self._handlers = dict(handlers)
        self._default = default
        self.created: list[tuple[UUID, str]] = []

    async def create(self, job: JobRecord) -> JobHandlerInterface:
        handler = self._handlers.get(job.kind, self._default)
        if handler is None:
            raise LookupError(f"no handler for job kind {job.kind!r}")
        self.created.append((job.id, job.kind))
        return handler


class InMemoryJobWakeupOpener:
    """The job-ready wakeup with no connection: hands back the notifier it was given and
    counts how often it was opened and closed (implements `JobWakeupOpenerInterface`)."""

    def __init__(self, notifier: JobReadyNotifierInterface) -> None:
        self._notifier = notifier
        self.opened = 0
        self.closed = 0

    async def open(self) -> JobReadyNotifierInterface:
        self.opened += 1
        return self._notifier

    async def close(self, notifier: JobReadyNotifierInterface) -> None:
        self.closed += 1


class _UtcClock:
    def now(self) -> datetime:
        return datetime.now(UTC)


class InMemoryQueueStore:
    """The rows both fakes read and write, standing in for the database."""

    def __init__(
        self,
        *,
        clock: ClockInterface | None = None,
        jitter: Callable[[], float] | None = None,
        on_ready: Callable[[UUID], None] | None = None,
        ledger: InMemoryLedgerRepository | None = None,
        drafts: JobEventDraftBuilderInterface | None = None,
    ) -> None:
        # The ledger the queue transitions are written to, and the builder of their drafts.
        self.ledger = InMemoryLedgerRepository(projects=None) if ledger is None else ledger
        self.drafts = JobEventDraftBuilder() if drafts is None else drafts
        self.clock: ClockInterface = clock if clock is not None else _UtcClock()
        # Stands in for SQL's `random()` in the nack backoff.
        self.jitter: Callable[[], float] = jitter if jitter is not None else lambda: 0.5
        self.on_ready = on_ready
        self.jobs: dict[UUID, JobRecord] = {}
        # job id -> the job ids it depends on, as `enqueue_batch` resolved them.
        self.dependencies: dict[UUID, tuple[UUID, ...]] = {}
        self.gates: dict[UUID, HumanGateRecord] = {}
        # The project ids announced, standing in for `NOTIFY vibey_job_ready`.
        self.notified: list[UUID] = []

    def announce(self, project_id: UUID) -> None:
        self.notified.append(project_id)
        if self.on_ready is not None:
            self.on_ready(project_id)


class FakeJobRepository:
    def __init__(
        self, jobs: list[JobRecord] | None = None, *, store: InMemoryQueueStore | None = None
    ) -> None:
        self.store = store if store is not None else InMemoryQueueStore()
        self.store.jobs.update({j.id: j for j in (jobs or [])})
        # The store's own dictionaries, so they are changed in place and never reassigned.
        self._jobs = self.store.jobs
        self.dependencies = self.store.dependencies
        self.calls: list[str] = []
        # Jobs a handler test runs without putting them in the queue (`adopt`): they exist for
        # the `job_dependency` foreign key but are not rows the test can list or claim.
        self._adopted: set[UUID] = set()

    async def enqueue(self, request: EnqueueRequest) -> JobRecord:
        """Idempotent on (project_id, idempotency_key), like the Postgres insert."""
        return (await self._enqueue_all([request]))[0]

    async def enqueue_batch(self, requests: Sequence[EnqueueRequest]) -> tuple[JobRecord, ...]:
        """All-or-nothing and idempotent per request, like the Postgres batch:
        nothing lands until every request has resolved its dependency keys. The ledger has
        no rollback, so an append that fails part-way through a batch is not modelled."""
        self.calls.append("enqueue_batch")
        return await self._enqueue_all(requests)

    async def _enqueue_all(self, requests: Sequence[EnqueueRequest]) -> tuple[JobRecord, ...]:
        by_key = {(job.project_id, job.idempotency_key): job for job in self._jobs.values()}
        staged: dict[UUID, JobRecord] = {}
        staged_dependencies: dict[UUID, tuple[UUID, ...]] = {}
        records: list[JobRecord] = []
        for request in requests:
            depends_on = [*request.depends_on]
            for dependency_id in depends_on:
                # The `job_dependency` foreign key: a dependency must be a job that exists.
                if (
                    dependency_id not in self._jobs
                    and dependency_id not in staged
                    and dependency_id not in self._adopted
                ):
                    raise LookupError(f"depends_on names unknown job {dependency_id}")
            for key in request.depends_on_keys:
                dependency = by_key.get((request.project_id, key))
                if dependency is None:
                    raise LookupError(f"depends_on_keys names unknown job {key!r}")
                depends_on.append(dependency.id)
            existing = by_key.get((request.project_id, request.idempotency_key))
            if existing is not None:
                records.append(existing)
                continue
            job = self._record(request)
            by_key[(job.project_id, job.idempotency_key)] = job
            staged[job.id] = job
            staged_dependencies[job.id] = tuple(depends_on)
            records.append(job)
        for job_id, job in staged.items():
            await self.store.ledger.append(
                self.store.drafts.enqueued(job, depends_on=staged_dependencies[job_id])
            )
        self._jobs.update(staged)
        self.dependencies.update(staged_dependencies)
        # One NOTIFY per project per transaction, and none for a replay that inserted nothing.
        for project_id in dict.fromkeys(job.project_id for job in staged.values()):
            self.store.announce(project_id)
        return tuple(records)

    async def list_for_cycle(
        self, project_id: UUID, *, cycle: int, kind: str
    ) -> tuple[JobRecord, ...]:
        return tuple(
            sorted(
                (
                    job
                    for job in self._jobs.values()
                    if job.project_id == project_id and job.cycle == cycle and job.kind == kind
                ),
                key=lambda job: (job.created_at, str(job.id)),
            )
        )

    def _record(self, request: EnqueueRequest) -> JobRecord:
        return JobRecord(
            id=uuid4(),
            project_id=request.project_id,
            cycle=request.cycle,
            phase=request.phase,
            kind=request.kind,
            state=JobState.READY,
            priority=0,
            work_item_id=request.work_item_id,
            payload=request.payload,
            requirement=request.requirement,
            idempotency_key=request.idempotency_key,
            attempts=0,
            max_attempts=request.max_attempts,
            run_after=request.run_after or self.store.clock.now(),
            lease_owner=None,
            lease_expires_at=None,
            assigned_engine=None,
            last_error=None,
            created_at=self.store.clock.now(),
            updated_at=self.store.clock.now(),
        )

    def _claimable(self) -> list[JobRecord]:
        """What `PostgresJobRepository._CLAIMABLE` admits, in its `_CLAIM_ORDER`: ready, due,
        every dependency succeeded; bumped jobs first (by place), then priority high to low,
        then the earlier due time, then id."""
        now = self.store.clock.now()

        def dependencies_met(job: JobRecord) -> bool:
            return all(
                (dependency := self._jobs.get(dependency_id)) is not None
                and dependency.state is JobState.SUCCEEDED
                for dependency_id in self.dependencies.get(job.id, ())
            )

        due = [
            job
            for job in self._jobs.values()
            if job.state is JobState.READY and job.run_after <= now and dependencies_met(job)
        ]
        return sorted(
            due,
            key=lambda job: (
                job.bump_seq is None,
                job.bump_seq or 0,
                -job.priority,
                ClaimOrder().rank(job.kind),
                job.run_after,
                str(job.id),
            ),
        )

    async def claim(self, project_id: UUID, *, owner: str, lease: timedelta) -> JobRecord | None:
        self.calls.append("claim")
        for job in self._claimable():
            if job.project_id == project_id:
                leased = self._leased_row(job, owner=owner, lease=lease)
                await self.store.ledger.append(self.store.drafts.claimed(leased))
                self._jobs[job.id] = leased
                return leased
        return None

    def lease(self, job_id: UUID, *, owner: str, lease: timedelta) -> JobRecord:
        """What `claim` does to the row it picks: leased to `owner`, one more attempt. For a
        test that must lease a particular job, not whichever the queue would hand out."""
        written = self._leased_row(self._jobs[job_id], owner=owner, lease=lease)
        self._jobs[job_id] = written
        return written

    def _leased_row(self, job: JobRecord, *, owner: str, lease: timedelta) -> JobRecord:
        return self._updated(
            job,
            state=JobState.LEASED,
            lease_owner=owner,
            lease_expires_at=self.store.clock.now() + lease,
            attempts=job.attempts + 1,
        )

    def _updated(self, job: JobRecord, **changes: object) -> JobRecord:
        """The row an UPDATE would leave, not yet stored."""
        return _with(job, updated_at=self.store.clock.now(), **changes)

    def _write(self, job: JobRecord, **changes: object) -> JobRecord:
        """Every UPDATE the repository makes also sets `updated_at = now()`."""
        written = self._updated(job, **changes)
        self._jobs[job.id] = written
        return written

    def expire_lease(self, job_id: UUID) -> None:
        """The worker died: its lease lapses, so `reap` requeues the job."""
        job = self._jobs[job_id]
        self._jobs[job_id] = _with(
            job, lease_expires_at=self.store.clock.now() - timedelta(seconds=1)
        )

    def rows(self) -> tuple[tuple[JobRecord, tuple[UUID, ...]], ...]:
        """Every row of the queue with the ids it depends on (adopted jobs are not rows)."""
        return tuple((job, self.dependencies.get(job.id, ())) for job in self._jobs.values())

    def seed_leased(self, job: JobRecord) -> None:
        """Puts a job a handler is about to run into the repository as the leased job it is, so
        what the handler enqueues can depend on it (the `job_dependency` foreign key)."""
        if job.id not in self._jobs:
            self._jobs[job.id] = _with(
                job,
                state=JobState.LEASED,
                lease_owner="seeded-worker",
                lease_expires_at=self.store.clock.now() + timedelta(hours=1),
            )

    def adopt(self, job: JobRecord) -> None:
        """Lets what a handler enqueues depend on `job` without making `job` a row of this
        queue: for the many handler tests that assert on the queue's contents."""
        self._adopted.add(job.id)

    def make_all_due(self) -> None:
        """Lets the backoff a nack scheduled pass, without a test sleeping through it."""
        now = self.store.clock.now()
        self._jobs.update(
            {
                job_id: _with(job, run_after=min(job.run_after, now))
                for job_id, job in self._jobs.items()
            }
        )

    async def claimable_projects(self) -> tuple[UUID, ...]:
        self.calls.append("claimable_projects")
        return tuple(dict.fromkeys(job.project_id for job in self._claimable()))

    async def heartbeat(self, job_id: UUID, *, owner: str, lease: timedelta) -> bool:
        self.calls.append("heartbeat")
        job = self._jobs.get(job_id)
        if job is None or job.lease_owner != owner or job.state is not JobState.LEASED:
            return False
        renewed = self._updated(job, lease_expires_at=self.store.clock.now() + lease)
        await self.store.ledger.append(self.store.drafts.lease_renewed(renewed, lease=lease))
        self._jobs[job_id] = renewed
        return True

    async def ack(self, job_id: UUID, *, owner: str) -> bool:
        self.calls.append("ack")
        job = self._jobs.get(job_id)
        if job is None or job.lease_owner != owner:
            return False
        done = self._updated(job, state=JobState.SUCCEEDED, lease_owner=None, lease_expires_at=None)
        await self.store.ledger.append(self.store.drafts.succeeded(done, owner=owner))
        self._jobs[job_id] = done
        return True

    async def nack(self, job_id: UUID, *, owner: str, error: Mapping[str, object]) -> bool:
        self.calls.append("nack")
        job = self._jobs.get(job_id)
        if job is None or job.lease_owner != owner:
            return False
        state = JobState.FAILED if job.attempts >= job.max_attempts else JobState.READY
        # Postgres: run_after = now() + least(2^attempts * 2s, 15min) * random().
        ceiling = min(timedelta(seconds=2 * 2**job.attempts), timedelta(minutes=15))
        failed = self._updated(
            job,
            state=state,
            lease_owner=None,
            lease_expires_at=None,
            run_after=self.store.clock.now() + ceiling * self.store.jitter(),
            last_error=dict(error),
        )
        await self.store.ledger.append(
            self.store.drafts.attempt_failed(failed, owner=owner, error=error)
        )
        self._jobs[job_id] = failed
        return True

    async def remove_dependencies(
        self, job_id: UUID, depends_on: Sequence[UUID], payload: Mapping[str, object]
    ) -> bool:
        if not await self.replace_payload(job_id, payload):
            return False
        kept = (d for d in self.dependencies.get(job_id, ()) if d not in depends_on)
        self.dependencies[job_id] = tuple(kept)
        return True

    async def replace_payload(self, job_id: UUID, payload: Mapping[str, object]) -> bool:
        job = self._jobs.get(job_id)
        waiting = (JobState.READY, JobState.AWAITING_HUMAN, JobState.AWAITING_CAPACITY)
        if job is None or job.state not in waiting:
            return False
        self._write(job, payload=dict(payload))
        return True

    async def park(
        self, job_id: UUID, *, owner: str, error: Mapping[str, object] | None = None
    ) -> bool:
        self.calls.append("park")
        job = self._jobs.get(job_id)
        if job is None or job.lease_owner != owner:
            return False
        parked = self._updated(
            job,
            state=JobState.AWAITING_HUMAN,
            lease_owner=None,
            lease_expires_at=None,
            attempts=max(job.attempts - 1, 0),
            last_error=job.last_error if error is None else dict(error),
        )
        await self.store.ledger.append(self.store.drafts.parked(parked, owner=owner))
        self._jobs[job_id] = parked
        return True

    async def grant_attempts(self, job_id: UUID, *, owner: str, max_attempts: int) -> bool:
        self.calls.append("grant_attempts")
        job = self._jobs.get(job_id)
        if job is None or job.lease_owner != owner or job.max_attempts >= max_attempts:
            return False
        granted = self._updated(job, max_attempts=max_attempts)
        await self.store.ledger.append(self.store.drafts.attempts_granted(granted, owner=owner))
        self._jobs[job_id] = granted
        return True

    async def defer(
        self,
        job_id: UUID,
        *,
        owner: str,
        retry_at: datetime,
        error: Mapping[str, object],
        keep_last_error: bool = False,
    ) -> bool:
        self.calls.append("defer")
        job = self._jobs.get(job_id)
        if job is None or job.lease_owner != owner or job.state is not JobState.LEASED:
            return False
        deferred = self._updated(
            job,
            state=JobState.READY,
            lease_owner=None,
            lease_expires_at=None,
            attempts=max(job.attempts - 1, 0),
            run_after=retry_at,
            last_error=job.last_error if keep_last_error else dict(error),
        )
        await self.store.ledger.append(
            self.store.drafts.deferred(deferred, owner=owner, error=error)
        )
        self._jobs[job_id] = deferred
        return True

    async def reap(self) -> int:
        """Every lapsed lease: requeued while attempts remain, parked once they are spent (one
        attempt refunded) with a `delivery_exhausted` gate in the shared store, as
        `PostgresQueueReapStore.reap_leases` does.

        In the store's order (`_EXPIRED`: `ORDER BY lease_expires_at, id`), and each at an
        instant of its own: the store reaps every lease in a transaction of its own, so each
        requeued job's `greatest(run_after, now())` is later than the one before, and the
        next claims hand them out in lapse order rather than by id."""
        now = self.store.clock.now()
        lapsed = sorted(
            (
                job
                for job in self._jobs.values()
                if job.state is JobState.LEASED
                and isinstance(job.phase, Phase)  # a newer vibey's phase is left for it
                and job.lease_expires_at is not None
                and job.lease_expires_at < now
            ),
            key=lambda job: (job.lease_expires_at or now, str(job.id)),
        )
        tick = timedelta(microseconds=1)
        for job in lapsed:
            now = max(self.store.clock.now(), now + tick)
            if job.attempts >= job.max_attempts:
                reaped = self._updated(
                    job,
                    state=JobState.AWAITING_HUMAN,
                    lease_owner=None,
                    lease_expires_at=None,
                    attempts=max(job.attempts - 1, 0),
                )
                await self._raise_delivery_exhausted(job, now)
            else:
                reaped = self._updated(
                    job,
                    state=JobState.READY,
                    lease_owner=None,
                    lease_expires_at=None,
                    run_after=max(job.run_after, now),
                )
            await self.store.ledger.append(
                self.store.drafts.lease_expired(
                    reaped, expired_owner=job.lease_owner, expired_at=job.lease_expires_at
                )
            )
            await self._settle_reaped(reaped)
        return len(lapsed)

    async def _settle_reaped(self, job: JobRecord) -> None:
        """The last write of one lapsed row's transaction, after its event."""
        self._jobs[job.id] = job

    async def _raise_delivery_exhausted(self, job: JobRecord, now: datetime) -> None:
        """The gate of a job parked by `reap`, judged and worded as the store does."""
        assert job.lease_expires_at is not None
        verdict = QueueReap.queue_reap_policy().judge_held(
            HeldWork(
                subject=str(job.id),
                queue=f"job:{job.project_id}",
                deadline_at=job.lease_expires_at,
                attempts=job.attempts,
                attempt_limit=job.max_attempts,
                holder=HolderState.UNKNOWN,
            ),
            now=now,
            thresholds=ReapThresholds(),
        )
        assert verdict is not None
        request = QueueReaper.delivery_exhausted_gate().request(kind=job.kind, verdict=verdict)
        await FakeHumanGateRepository(store=self.store).raise_gate(job.project_id, job.id, request)

    async def assign_engine(self, job_id: UUID, *, owner: str, engine_id: EngineId) -> bool:
        self.calls.append("assign_engine")
        job = self._jobs.get(job_id)
        if job is None or job.lease_owner != owner or job.state is not JobState.LEASED:
            return False
        self._write(job, assigned_engine=engine_id.value)
        return True

    async def count_unsettled(
        self, project_id: UUID, *, cycle: int, phase: Phase, exclude: UUID | None = None
    ) -> int:
        terminal = {JobState.SUCCEEDED, JobState.FAILED, JobState.CANCELLED}
        return sum(
            1
            for job in self._jobs.values()
            if job.project_id == project_id
            and job.cycle == cycle
            and job.phase is phase
            and job.state not in terminal
            and job.id != exclude
        )

    def _leased(self, project_id: UUID | None) -> list[JobRecord]:
        return [
            job
            for job in self._jobs.values()
            if job.state is JobState.LEASED and project_id in (None, job.project_id)
        ]

    async def recover_leased(self, project_id: UUID | None) -> int:
        self.calls.append("recover_leased")
        now = self.store.clock.now()
        leased = self._leased(project_id)
        for job in leased:
            self._jobs[job.id] = replace(
                job,
                state=JobState.READY,
                lease_owner=None,
                lease_expires_at=None,
                assigned_engine=None,
                run_after=max(job.run_after, now),
            )
        return len(leased)

    async def count_leased(self, project_id: UUID | None) -> int:
        return len(self._leased(project_id))

    async def queue_depth(self, project_id: UUID) -> Mapping[StoredJobState, int]:
        from collections import Counter

        counts: Counter[StoredJobState] = Counter({state: 0 for state in JobState})
        for job in self._jobs.values():
            if job.project_id == project_id:
                counts[job.state] += 1
        return dict(counts)

    async def get(self, job_id: UUID) -> JobRecord | None:
        return self._jobs.get(job_id)


class FakeHumanGateRepository:
    def __init__(
        self,
        *,
        store: InMemoryQueueStore | None = None,
        dispatch_records: "FakeDispatchingJobRecords | None" = None,
    ) -> None:
        self.store = store if store is not None else InMemoryQueueStore()
        self.calls: list[str] = []
        self.accounts: dict[UUID, str | None] = {}
        # The RabbitMQ backend's: an answer that re-readies a job also dispatches it.
        self._dispatch_records = dispatch_records

    @property
    def raised(self) -> list[HumanGateRecord]:
        """Every gate, oldest first. A copy: assign a list to replace the rows."""
        return sorted(self.store.gates.values(), key=self._age)

    @raised.setter
    def raised(self, records: list[HumanGateRecord]) -> None:
        self.store.gates.clear()
        self.store.gates.update({record.gate_id: record for record in records})

    @staticmethod
    def _age(record: HumanGateRecord) -> tuple[datetime, str]:
        return (record.raised_at, str(record.gate_id))

    async def get(self, gate_id: UUID) -> HumanGateRecord | None:
        return self.store.gates.get(gate_id)

    async def raise_gate(
        self, project_id: UUID, job_id: UUID | None, request: HumanGateRequest
    ) -> HumanGateRecord:
        self.calls.append("raise_gate")
        record = HumanGateRecord(
            gate_id=uuid4(),
            project_id=project_id,
            job_id=job_id,
            kind=request.kind,
            prompt=request.prompt,
            options=request.options,
            default_answer=request.default_answer,
            answer=None,
            raised_at=self.store.clock.now(),
            timeout_at=request.timeout_at,
            answered_at=None,
            answered_by=None,
        )
        self.store.gates[record.gate_id] = record
        return record

    async def answer(
        self,
        gate_id: UUID,
        *,
        answer: Mapping[str, object],
        answered_by: str,
        account: str | None = None,
        request_id: str | None = None,
    ) -> HumanGateRecord:
        outcome = await self.answer_once(
            gate_id,
            answer=answer,
            answered_by=answered_by,
            account=account,
            request_id=request_id if request_id is not None else str(uuid4()),
        )
        return outcome.record

    async def answer_once(
        self,
        gate_id: UUID,
        *,
        answer: Mapping[str, object],
        answered_by: str,
        account: str | None,
        request_id: str,
    ) -> GateAnswerOutcome:
        """The Postgres repository's compare-and-set, in memory: an open gate is answered
        once; the same request and answer again is a replay; anything else is refused.

        The answer is kept and compared as the JSON column has it, so a tuple is a
        list, and `True` is not `1`."""
        self.calls.append("answer")
        given = json.loads(json.dumps(dict(answer)))
        existing = self.store.gates.get(gate_id)
        if existing is None:
            raise UnknownGate(f"no gate {gate_id}")
        if existing.answered_at is not None:
            same_request = existing.answer_request_id == request_id
            if same_request and json.dumps(existing.answer, sort_keys=True) == json.dumps(
                given, sort_keys=True
            ):
                return GateAnswerOutcome(record=existing, replayed=True)
            raise GateAlreadyAnswered(
                gate_id,
                answered_by=existing.answered_by,
                answered_at=existing.answered_at,
                same_request=same_request,
            )
        answered = replace(
            existing,
            answer=given,
            answered_at=self.store.clock.now(),
            answered_by=answered_by,
            answer_request_id=request_id,
        )
        # The job moves first: a release that cannot be ledgered leaves the gate open.
        readied = await self._move_job(answered)
        self.accounts[gate_id] = account
        self.store.gates[gate_id] = answered
        if readied is not None and self._dispatch_records is not None:
            await self._dispatch_records.redispatch(readied)
        return GateAnswerOutcome(record=answered)

    async def _release_job(self, gate: HumanGateRecord) -> None:
        readied = await self._move_job(gate)
        if readied is not None and self._dispatch_records is not None:
            await self._dispatch_records.redispatch(readied)

    async def _move_job(self, gate: HumanGateRecord) -> JobRecord | None:
        """Answering moves the parked job in the same transaction: cancelled when a defect
        is abandoned, otherwise ready and announced. A job not parked is left as it is.
        Returns the job it made ready."""
        if gate.job_id is None:
            return None
        abandoned = Defect.defect_answers().abandons(gate.kind, gate.answer)
        job = self.store.jobs.get(gate.job_id)
        if job is not None and job.state is JobState.AWAITING_HUMAN:
            now = self.store.clock.now()
            moved = _with(
                job,
                state=JobState.CANCELLED if abandoned else JobState.READY,
                run_after=job.run_after if abandoned else max(job.run_after, now),
                updated_at=now,
            )
            if not abandoned:
                await self.store.ledger.append(
                    self.store.drafts.released(
                        moved,
                        gate_id=gate.gate_id,
                        gate_kind=gate.kind,
                        answered_by=gate.answered_by,
                    )
                )
            self.store.jobs[job.id] = moved
        if not abandoned:
            self.store.announce(gate.project_id)
        if abandoned or job is None or job.state is not JobState.AWAITING_HUMAN:
            return None
        return self.store.jobs[job.id]

    async def latest_for_job(
        self, job_id: UUID, *, include_queue_gates: bool = False
    ) -> HumanGateRecord | None:
        matching = [
            record
            for record in self.raised
            if record.job_id == job_id
            and (include_queue_gates or record.kind not in Job.QUEUE_GATE_KINDS)
        ]
        return matching[-1] if matching else None

    async def open_for_project(self, project_id: UUID) -> tuple[HumanGateRecord, ...]:
        return tuple(
            record
            for record in self.raised
            if record.project_id == project_id and record.answered_at is None
        )

    async def open_all(self) -> tuple[HumanGateRecord, ...]:
        return tuple(record for record in self.raised if record.answered_at is None)


async def handle_leased(handler: JobHandlerInterface, job: JobRecord) -> Queue.Outcome:
    """Runs `handler` on `job` as a worker would: the job exists for the handler's repository. Handlers enqueue follow-ups that depend on their own job, and a dependency on a
    job that does not exist is refused (as Postgres refuses it)."""
    jobs = getattr(handler, "_jobs", None)
    if isinstance(jobs, FakeJobRepository):
        jobs.adopt(job)
    return await handler.handle(job)


def _with(job: JobRecord, **overrides: object) -> JobRecord:
    from dataclasses import replace

    return replace(job, **overrides)  # type: ignore[arg-type]


def make_job(
    project_id: UUID,
    *,
    state: JobState = JobState.READY,
    max_attempts: int = 7,
    attempts: int = 0,
    run_after: datetime | None = None,
    priority: int = 0,
    kind: str = "build.implement",
) -> JobRecord:
    now = datetime.now(UTC)
    return JobRecord(
        id=uuid4(),
        project_id=project_id,
        cycle=1,
        phase=Phase.BUILD,
        kind=kind,
        state=state,
        priority=priority,
        work_item_id=None,
        payload={},
        requirement={},
        idempotency_key=f"key-{uuid4()}",
        attempts=attempts,
        max_attempts=max_attempts,
        run_after=run_after or now,
        lease_owner=None,
        lease_expires_at=None,
        assigned_engine=None,
        last_error=None,
        created_at=now,
        updated_at=now,
    )


class RecordingQueueConsumerControl:
    """`QueueConsumerControlInterface` that records what a worker told it."""

    def __init__(self, returned: int = 0) -> None:
        self.prefetch: list[int] = []
        self.drains = 0
        self._returned = returned

    def set_prefetch(self, n: int) -> None:
        self.prefetch.append(n)

    async def drain(self) -> int:
        self.drains += 1
        return self._returned
