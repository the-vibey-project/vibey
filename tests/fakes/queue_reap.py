# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The queue reaper's store in memory, judging with the production reap policy."""

from dataclasses import replace
from datetime import datetime
from uuid import UUID, uuid4

from tests.fakes.project_events import ProjectEvents
from tests.fakes.queue import FakeHumanGateRepository, InMemoryQueueStore
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.services.bus_dead_letter_handler import BusDeadLetterHandler
from vibey.application.engine.services.queue_reaper import QueueReaper
from vibey.domain.engine.models.held_work import HeldWork
from vibey.domain.engine.models.holder_state import HolderState
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.models.queue_depth import QueueDepth
from vibey.domain.engine.models.reap_action import ReapAction
from vibey.domain.engine.models.reap_source import ReapSource
from vibey.domain.engine.models.reap_thresholds import ReapThresholds
from vibey.domain.engine.services.dead_letter import DeadLetter
from vibey.domain.engine.services.queue_reap import QueueReap
from vibey.domain.engine.services.reap_verdict import ReapVerdict
from vibey.infrastructure.engine.repositories.reap_event_draft_builder import ReapEventDraftBuilder


class InMemoryQueueReapStore:
    """Implements `QueueReapStoreInterface`."""

    def __init__(
        self,
        events: ProjectEvents,
        queue: InMemoryQueueStore,
        gates: FakeHumanGateRepository,
        *,
        thresholds: ReapThresholds,
    ) -> None:
        self._events = events
        self._queue = queue
        self._gates = gates
        self._thresholds = thresholds
        self._parked: set[str] = set()
        self._sightings: dict[tuple[str, ...], tuple[UUID, ReapVerdict]] = {}

    async def preview_leases(self) -> tuple[ReapVerdict, ...]:
        return tuple(v for job in self._expired() if (v := self._judge(job)) is not None)

    async def reap_leases(self) -> tuple[ReapVerdict, ...]:
        reaped = []
        for job in self._expired():
            verdict = self._judge(job)
            if verdict is None:
                continue
            now = self._queue.clock.now()
            if verdict.action is ReapAction.REQUEUE:
                self._queue.jobs[job.id] = replace(
                    job,
                    state=JobState.READY,
                    lease_owner=None,
                    updated_at=now,
                    lease_expires_at=None,
                    run_after=max(job.run_after, now),
                )
            else:
                self._queue.jobs[job.id] = replace(
                    job,
                    state=JobState.AWAITING_HUMAN,
                    lease_owner=None,
                    updated_at=now,
                    lease_expires_at=None,
                    attempts=max(job.attempts - 1, 0),
                )
                request = QueueReaper.delivery_exhausted_gate().request(
                    kind=job.kind, verdict=verdict
                )
                await self._gates.raise_gate(job.project_id, job.id, request)
            assert isinstance(job.phase, Phase)
            await self._events.ledger.append(
                ReapEventDraftBuilder().draft(
                    verdict,
                    project_id=job.project_id,
                    cycle=job.cycle,
                    phase=job.phase,
                    job_id=job.id,
                    at=now,
                )
            )
            reaped.append(verdict)
        return tuple(reaped)

    async def ready_depths(self) -> tuple[tuple[UUID, QueueDepth], ...]:
        now = self._queue.clock.now()
        ready: dict[UUID, list[datetime]] = {}
        for job in self._queue.jobs.values():
            waits_on = [self._queue.jobs[i] for i in self._queue.dependencies.get(job.id, ())]
            if (
                job.state is JobState.READY
                and job.run_after <= now
                and isinstance(job.phase, Phase)
                and all(other.state is JobState.SUCCEEDED for other in waits_on)
            ):
                since = max([job.run_after, *(other.updated_at for other in waits_on)])
                ready.setdefault(job.project_id, []).append(since)
        return tuple(
            (
                project_id,
                QueueDepth(
                    queue=f"job:{project_id}",
                    ready=len(since),
                    unacked=0,
                    consumers=None,
                    oldest_ready_age_seconds=max(0.0, (now - min(since)).total_seconds()),
                    source=ReapSource.JOB_QUEUE,
                ),
            )
            for project_id, since in ready.items()
        )

    async def parked_count(self, queue: str) -> int:
        return sum(
            1
            for job in self._queue.jobs.values()
            if job.kind == BusDeadLetterHandler.BUS_DEAD_LETTER_KIND
            and job.payload.get("queue") == queue
        )

    async def park_dead_letter(
        self, project_id: UUID, item: DeadLetter, verdict: ReapVerdict, *, origin_owned: bool
    ) -> UUID | None:
        if item.identity in self._parked:
            return None
        project = await self._events.require(project_id)
        assert isinstance(project.phase, Phase)
        body = item.payload_object()
        payload: dict[str, object] = {
            "origin_owned": origin_owned,
            "queue": item.queue,
            "origin_queue": item.origin_queue,
            "reason": item.reason,
            "identity": item.identity,
            "first_death_at": item.first_death_at,
            "truncated": item.truncated,
            "payload": body,
        }
        if body is None:
            payload["body"] = item.body
        now = self._queue.clock.now()
        job = JobRecord(
            id=uuid4(),
            project_id=project_id,
            cycle=project.cycle,
            phase=project.phase,
            kind=BusDeadLetterHandler.BUS_DEAD_LETTER_KIND,
            state=JobState.AWAITING_HUMAN,
            priority=0,
            work_item_id=None,
            payload=payload,
            requirement={},
            idempotency_key=f"bus.dead_letter:{item.identity}",
            attempts=0,
            max_attempts=1,
            run_after=now,
            lease_owner=None,
            lease_expires_at=None,
            assigned_engine=None,
            last_error=None,
            created_at=now,
            updated_at=now,
        )
        self._queue.jobs[job.id] = job
        self._parked.add(item.identity)
        await self._gates.raise_gate(
            project_id, job.id, BusDeadLetterHandler.bus_dead_letter_gate().request(payload)
        )
        await self._events.ledger.append(
            ReapEventDraftBuilder().draft(
                verdict,
                project_id=project_id,
                cycle=project.cycle,
                phase=project.phase,
                job_id=job.id,
                at=now,
                provenance=Provenance.UNTRUSTED,
            )
        )
        return job.id

    async def record_sighting(self, project_id: UUID, verdict: ReapVerdict) -> bool:
        if verdict.sighting in self._sightings:
            return False
        await self._append(project_id, verdict)
        self._sightings[verdict.sighting] = (project_id, verdict)
        return True

    async def open_sightings(self) -> tuple[tuple[UUID, ReapVerdict], ...]:
        return tuple(self._sightings.values())

    async def record_cleared(self, project_id: UUID, verdict: ReapVerdict) -> bool:
        if verdict.sighting not in self._sightings:
            return False
        await self._append(project_id, verdict.cleared())
        del self._sightings[verdict.sighting]
        return True

    async def _append(self, project_id: UUID, verdict: ReapVerdict) -> None:
        project = await self._events.require(project_id)
        assert isinstance(project.phase, Phase)
        trusted = verdict.source is ReapSource.JOB_QUEUE
        await self._events.ledger.append(
            ReapEventDraftBuilder().draft(
                verdict,
                project_id=project_id,
                cycle=project.cycle,
                phase=project.phase,
                job_id=None,
                at=self._queue.clock.now(),
                provenance=Provenance.TRUSTED if trusted else Provenance.UNTRUSTED,
            )
        )

    def _expired(self) -> list[JobRecord]:
        now = self._queue.clock.now()
        found = [
            job
            for job in self._queue.jobs.values()
            if job.state is JobState.LEASED
            and job.lease_expires_at is not None
            and job.lease_expires_at < now
            and isinstance(job.phase, Phase)
        ]
        return sorted(found, key=lambda job: (job.lease_expires_at, job.id))

    def _judge(self, job: JobRecord) -> ReapVerdict | None:
        assert job.lease_expires_at is not None
        return QueueReap.queue_reap_policy().judge_held(
            HeldWork(
                subject=str(job.id),
                queue=f"job:{job.project_id}",
                deadline_at=job.lease_expires_at,
                attempts=job.attempts,
                attempt_limit=job.max_attempts,
                holder=HolderState.UNKNOWN,
            ),
            now=self._queue.clock.now(),
            thresholds=self._thresholds,
        )
