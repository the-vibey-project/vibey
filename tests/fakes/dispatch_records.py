# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""In-memory twins of the RabbitMQ backend's job rows and outbox writer (ADR-0044 §4)."""

from collections.abc import Sequence
from datetime import datetime, timedelta
from uuid import UUID

from tests.fakes.queue import FakeJobRepository, InMemoryQueueStore
from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.domain.engine.models.dispatch_snapshot import DispatchSnapshot
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.services.job_dispatch import JobDispatch
from vibey.infrastructure.bootstrap.models.amqp_publish_error import AmqpPublishError
from vibey.infrastructure.engine.services.interfaces.dispatch_publisher_interface import (
    DispatchPublisherInterface,
)


class FakeDispatchOutboxWriter:
    """One row per job and generation, as the outbox's unique key allows."""

    def __init__(self) -> None:
        self.written: list[JobDispatch] = []
        self._keys: set[str] = set()

    async def write(self, conn: object, dispatch: JobDispatch, *, key_suffix: str = "") -> bool:
        key = f"dispatch:{dispatch.job_id}:{dispatch.dispatch_seq}{key_suffix}"
        if key in self._keys:
            return False
        self._keys.add(key)
        self.written.append(dispatch)
        return True


class FakeDispatchingJobRecords(FakeJobRepository):
    def __init__(
        self,
        *,
        writer: FakeDispatchOutboxWriter,
        store: InMemoryQueueStore | None = None,
    ) -> None:
        super().__init__(store=store)
        self.writer = writer
        self.dispatch_seq: dict[UUID, int] = {}
        self.dispatched_at: dict[UUID, datetime | None] = {}

    def _deps_met(self, job_id: UUID) -> bool:
        return all(
            dependency in self._jobs and self._jobs[dependency].state is JobState.SUCCEEDED
            for dependency in self.dependencies.get(job_id, ())
        )

    async def _dispatch(self, job: JobRecord) -> JobDispatch:
        """A new generation for `job`, unsent, with its outbox row."""
        seq = self.dispatch_seq.get(job.id, 0) + 1
        self.dispatch_seq[job.id] = seq
        self.dispatched_at[job.id] = None
        dispatch = JobDispatch(job.id, job.project_id, seq, job.kind, job.run_after)
        await self.writer.write(None, dispatch)
        return dispatch

    async def _release(self, job: JobRecord) -> JobDispatch | None:
        if (
            job.state is JobState.READY
            and self.dispatch_seq.get(job.id, 0) == 0
            and self._deps_met(job.id)
        ):
            return await self._dispatch(job)
        return None

    async def enqueue(self, request: EnqueueRequest) -> JobRecord:
        record = await super().enqueue(request)
        await self._release(record)
        return record

    async def enqueue_batch(self, requests: Sequence[EnqueueRequest]) -> tuple[JobRecord, ...]:
        records = await super().enqueue_batch(requests)
        for record in records:
            await self._release(record)
        return records

    async def ack_and_release(
        self, job_id: UUID, *, owner: str
    ) -> tuple[bool, tuple[JobDispatch, ...]]:
        if not await super().ack(job_id, owner=owner):
            return False, ()
        released = [
            await self._release(job)
            for job in list(self._jobs.values())
            if job_id in self.dependencies.get(job.id, ())
        ]
        return True, tuple(dispatch for dispatch in released if dispatch is not None)

    async def ack(self, job_id: UUID, *, owner: str) -> bool:
        return (await self.ack_and_release(job_id, owner=owner))[0]

    async def claim_dispatched(
        self, dispatch: JobDispatch, *, owner: str, lease: timedelta
    ) -> JobRecord | None:
        job = self._jobs.get(dispatch.job_id)
        now = self.store.clock.now()
        if (
            job is None
            or job.project_id != dispatch.project_id
            or self.dispatch_seq.get(job.id, 0) != dispatch.dispatch_seq
            or not (
                job.state is JobState.READY
                or (job.state is JobState.LEASED and (job.lease_expires_at or now) < now)
            )
            or job.run_after > now
            or not self._deps_met(job.id)
        ):
            return None
        return self.lease(job.id, owner=owner, lease=lease)

    async def snapshot(self, job_id: UUID) -> DispatchSnapshot | None:
        job = self._jobs.get(job_id)
        if job is None:
            return None
        return DispatchSnapshot(
            state=job.state.value,
            dispatch_seq=self.dispatch_seq.get(job_id, 0),
            run_after=job.run_after,
            lease_expires_at=job.lease_expires_at,
            deps_met=self._deps_met(job_id),
        )

    async def mark_dispatched(self, job_id: UUID, dispatch_seq: int) -> bool:
        if self.dispatch_seq.get(job_id) != dispatch_seq:
            return False
        self.dispatched_at[job_id] = self.store.clock.now()
        return True


class FakeDispatchRelay:
    """`DispatchRelayInterface` over the fake writer's rows, with a real publisher."""

    def __init__(
        self,
        publisher: DispatchPublisherInterface,
        writer: FakeDispatchOutboxWriter,
        records: FakeDispatchingJobRecords,
    ) -> None:
        self._publisher = publisher
        self._writer = writer
        self._records = records
        self._sent = 0
        self.fail_next = 0

    async def publish(self, dispatch: JobDispatch) -> None:
        if self.fail_next > 0:
            self.fail_next -= 1
            raise AmqpPublishError("the fake broker refused the publish")
        await self._publisher.publish(dispatch)

    async def drain(self, limit: int | None = None) -> int:
        sent = 0
        for dispatch in self._writer.written[self._sent :][:limit]:
            try:
                await self.publish(dispatch)
            except AmqpPublishError:
                break
            await self._records.mark_dispatched(dispatch.job_id, dispatch.dispatch_seq)
            self._sent += 1
            sent += 1
        return sent

    async def flush_soon(self) -> None:
        await self.drain()
