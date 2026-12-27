# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The engine dispatch store in memory, read from the shared queue and ledger."""

from collections.abc import Mapping, Sequence
from dataclasses import replace
from datetime import datetime
from uuid import UUID

from tests.fakes.project_events import ProjectEvents
from tests.fakes.queue import InMemoryQueueStore
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.local_session import LocalSession
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.wrong_phase import WrongPhase
from vibey.domain.engine.services.engine import Engine


class InMemoryEngineDispatchStore:
    """Implements `EngineDispatchStorePortInterface`."""

    def __init__(self, events: ProjectEvents, queue: InMemoryQueueStore) -> None:
        self._events = events
        self._queue = queue

    async def in_flight(self, *, excluding: UUID) -> Mapping[EngineId, int]:
        now = self._queue.clock.now()
        taken: dict[EngineId, int] = {}
        for job in self._queue.jobs.values():
            if (
                job.id != excluding
                and job.state is JobState.LEASED
                and job.lease_expires_at is not None
                and job.lease_expires_at > now
                and job.assigned_engine is not None
                and (engine := Engine.engine_id_parser().known(job.assigned_engine)) is not None
            ):
                taken[engine] = taken.get(engine, 0) + 1
        return taken

    async def slot_wait_started(
        self, project_id: UUID, job_id: UUID, attempt: int
    ) -> datetime | None:
        return min(
            (
                e.produced_at
                for e in await self._of(project_id, EventKind.ENGINE_SLOT_WAIT_STARTED)
                if e.job_id == job_id and str(e.payload.get("attempt")) == str(attempt)
            ),
            default=None,
        )

    async def record_slot_wait(
        self, job: JobRecord, *, payload: Mapping[str, object], at: datetime
    ) -> datetime:
        started = await self.slot_wait_started(job.project_id, job.id, job.attempts)
        if started is not None:
            return started
        await self._record(job, EventKind.ENGINE_SLOT_WAIT_STARTED, payload, at)
        return at

    async def paid_overflow_count(self, project_id: UUID, *, since: datetime) -> int:
        chosen = await self._of(project_id, EventKind.ENGINE_OVERFLOW_SELECTED)
        return sum(1 for e in chosen if e.produced_at >= since)

    async def reserve_overflow(
        self,
        job: JobRecord,
        *,
        engine_id: EngineId,
        payload: Mapping[str, object],
        cap: int,
        since: datetime,
        at: datetime,
    ) -> bool:
        today = await self.paid_overflow_count(job.project_id, since=since)
        if today >= cap:
            return False
        counted = {
            **payload,
            "paid_overflow_today": today,
            "cap_remaining": cap - today,
            "cap_remaining_after": cap - today - 1,
        }
        await self._record(
            job, EventKind.ENGINE_OVERFLOW_SELECTED, counted, at, engine_id=engine_id
        )
        return True

    async def latest_measurement(self, project_id: UUID) -> Mapping[str, object] | None:
        measured = await self._of(project_id, EventKind.ENGINE_DISPATCH_MEASURED)
        return dict(measured[-1].payload) if measured else None

    async def local_sessions(
        self, project_id: UUID, engines: Sequence[EngineId], *, since: datetime, until: datetime
    ) -> tuple[LocalSession, ...]:
        spans: dict[tuple[UUID, EngineId], list[datetime]] = {}
        for event in await self._events.ledger.all_for_project(project_id):
            if (
                event.phase is Phase.BUILD
                and event.job_id is not None
                and event.engine_id in engines
                and since <= event.produced_at < until
            ):
                spans.setdefault((event.job_id, event.engine_id), []).append(event.produced_at)
        return tuple(
            LocalSession(engine_id=engine, started_at=min(at), ended_at=max(at))
            for (_, engine), at in spans.items()
        )

    async def record_measurement(
        self, project_id: UUID, *, payload: Mapping[str, object], at: datetime
    ) -> None:
        project = await self._events.require(project_id)
        await self._events.append(project, EventKind.ENGINE_DISPATCH_MEASURED, payload, at)

    async def _of(self, project_id: UUID, kind: EventKind) -> list[LedgerEvent]:
        events = await self._events.ledger.all_for_project(project_id)
        return [e for e in events if e.kind is kind]

    async def _record(
        self,
        job: JobRecord,
        kind: EventKind,
        payload: Mapping[str, object],
        at: datetime,
        *,
        engine_id: EngineId | None = None,
    ) -> None:
        if not isinstance(job.phase, Phase):
            raise WrongPhase(f"job {job.id} is in a phase this vibey does not know")
        project = await self._events.require(job.project_id)
        await self._events.append(
            replace(project, cycle=job.cycle, phase=job.phase),
            kind,
            payload,
            at,
            engine_id=engine_id,
            job_id=job.id,
        )
