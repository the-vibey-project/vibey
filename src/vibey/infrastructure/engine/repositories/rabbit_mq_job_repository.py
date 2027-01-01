# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The job queue over RabbitMQ (ADR-0044): PostgreSQL holds the truth, the broker the order.

A delivery is a pointer at one generation of one row. The fenced claim decides; a delivery
that claims nothing is dropped or delayed, never trusted.
"""

import dataclasses
from collections.abc import Mapping, Sequence
from datetime import datetime, timedelta
from typing import Any
from uuid import UUID

from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.logger_interface import LoggerInterface
from vibey.domain.engine.models.dispatch_verdict import DispatchVerdict
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.malformed_dispatch import MalformedDispatch
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.queue_rabbit_mq_config import QueueRabbitMqConfig
from vibey.domain.engine.services.interfaces.dispatch_miss_policy_interface import (
    DispatchMissPolicyInterface,
)
from vibey.domain.engine.services.interfaces.queue_names_interface import QueueNamesInterface
from vibey.domain.engine.services.job_dispatch import JobDispatch
from vibey.infrastructure.bootstrap.services.interfaces.amqp_client_interface import (
    AmqpClientInterface,
)
from vibey.infrastructure.bootstrap.services.interfaces.amqp_delivery_interface import (
    AmqpDeliveryInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.dispatching_job_records_interface import (
    DispatchingJobRecordsInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.rabbit_mq_job_repository_interface import (
    RabbitMqJobRepositoryInterface,
)
from vibey.infrastructure.engine.services.interfaces.dispatch_relay_interface import (
    DispatchRelayInterface,
)
from vibey.infrastructure.engine.services.interfaces.project_deliveries_interface import (
    ProjectDeliveriesInterface,
)


class RabbitMqJobRepository(RabbitMqJobRepositoryInterface):
    def __init__(
        self,
        *,
        records: DispatchingJobRecordsInterface,
        relay: DispatchRelayInterface,
        deliveries: ProjectDeliveriesInterface,
        policy: DispatchMissPolicyInterface,
        client: AmqpClientInterface,
        names: QueueNamesInterface,
        settings: QueueRabbitMqConfig,
        clock: ClockInterface,
        logger: LoggerInterface,
    ) -> None:
        self._records = records
        self._relay = relay
        self._deliveries = deliveries
        self._policy = policy
        self._client = client
        self._names = names
        self._settings = settings
        self._clock = clock
        self._logger = logger
        self._claimed_before = False
        self._reconciled_at: datetime | None = None

    async def enqueue(self, request: EnqueueRequest) -> JobRecord:
        job = await self._records.enqueue(request)
        await self._relay.flush_soon()
        return job

    async def enqueue_batch(self, requests: Sequence[EnqueueRequest]) -> tuple[JobRecord, ...]:
        jobs = await self._records.enqueue_batch(requests)
        await self._relay.flush_soon()
        return jobs

    async def list_for_cycle(
        self, project_id: UUID, *, cycle: int, kind: str
    ) -> tuple[JobRecord, ...]:
        return await self._records.list_for_cycle(project_id, cycle=cycle, kind=kind)

    async def claim(self, project_id: UUID, *, owner: str, lease: timedelta) -> JobRecord | None:
        await self._deliveries.ensure_started(project_id)
        first, self._claimed_before = not self._claimed_before, True
        delivery = self._deliveries.next_buffered()
        if delivery is None and first:
            await self._deliveries.wait_buffered(
                timedelta(seconds=self._settings.first_claim_wait_seconds)
            )
            delivery = self._deliveries.next_buffered()
        while delivery is not None:
            dispatch = await self._read(delivery, project_id)
            if dispatch is not None:
                job = await self._records.claim_dispatched(dispatch, owner=owner, lease=lease)
                if job is not None:
                    self._deliveries.hold(job.id, delivery)
                    return job
                if not await self._missed(delivery, dispatch):
                    return None
            delivery = self._deliveries.next_buffered()
        return None

    async def claimable_projects(self) -> tuple[UUID, ...]:
        return await self._records.claimable_projects()

    async def heartbeat(self, job_id: UUID, *, owner: str, lease: timedelta) -> bool:
        return await self._records.heartbeat(job_id, owner=owner, lease=lease)

    async def ack(self, job_id: UUID, *, owner: str) -> bool:
        return await self._landed("ack", job_id, await self._records.ack(job_id, owner=owner))

    async def nack(self, job_id: UUID, *, owner: str, error: Mapping[str, object]) -> bool:
        written = await self._records.nack(job_id, owner=owner, error=error)
        return await self._landed("nack", job_id, written)

    async def defer(
        self,
        job_id: UUID,
        *,
        owner: str,
        retry_at: datetime,
        error: Mapping[str, object],
        keep_last_error: bool = False,
    ) -> bool:
        written = await self._records.defer(
            job_id, owner=owner, retry_at=retry_at, error=error, keep_last_error=keep_last_error
        )
        return await self._landed("defer", job_id, written)

    async def remove_dependencies(
        self, job_id: UUID, depends_on: Sequence[UUID], payload: Mapping[str, object]
    ) -> bool:
        removed = await self._records.remove_dependencies(job_id, depends_on, payload)
        await self._relay.flush_soon()
        return removed

    async def replace_payload(self, job_id: UUID, payload: Mapping[str, object]) -> bool:
        return await self._records.replace_payload(job_id, payload)

    async def park(
        self, job_id: UUID, *, owner: str, error: Mapping[str, object] | None = None
    ) -> bool:
        return await self._landed(
            "park", job_id, await self._records.park(job_id, owner=owner, error=error)
        )

    async def grant_attempts(self, job_id: UUID, *, owner: str, max_attempts: int) -> bool:
        return await self._records.grant_attempts(job_id, owner=owner, max_attempts=max_attempts)

    async def reap(self) -> int:
        """The reconciler, at most once per interval: reap leases, re-send what looks
        lost, drain the outbox and park what the broker gave up on."""
        now = self._clock.now()
        interval = timedelta(seconds=self._settings.reconcile_interval_seconds)
        if self._reconciled_at is not None and now - self._reconciled_at < interval:
            return 0
        self._reconciled_at = now
        reaped = swept = relayed = parked = malformed = 0
        try:
            reaped = await self._records.reap()
        except Exception as exc:
            self._step_failed("reap", exc)
        try:
            swept = await self._records.sweep_lost(
                redispatch_after=timedelta(seconds=self._settings.redispatch_after_seconds),
                limit=self._settings.sweep_batch,
            )
        except Exception as exc:
            self._step_failed("sweep", exc)
        try:
            relayed = await self._relay.drain()
        except Exception as exc:
            self._step_failed("relay", exc)
        try:
            parked, malformed = await self._drain_dead()
        except Exception as exc:
            self._step_failed("dead", exc)
        self._logger.info(
            "queue.reconciled",
            reaped=reaped,
            swept=swept,
            relayed=relayed,
            dead_parked=parked,
            dead_malformed=malformed,
            elapsed_ms=round((self._clock.now() - now).total_seconds() * 1000, 3),
        )
        return reaped

    async def recover_leased(self, project_id: UUID | None) -> int:
        return await self._records.recover_leased(project_id)

    async def count_leased(self, project_id: UUID | None) -> int:
        return await self._records.count_leased(project_id)

    async def assign_engine(self, job_id: UUID, *, owner: str, engine_id: EngineId) -> bool:
        return await self._records.assign_engine(job_id, owner=owner, engine_id=engine_id)

    async def count_unsettled(
        self, project_id: UUID, *, cycle: int, phase: Phase, exclude: UUID | None = None
    ) -> int:
        return await self._records.count_unsettled(
            project_id, cycle=cycle, phase=phase, exclude=exclude
        )

    async def queue_depth(self, project_id: UUID) -> Mapping[Any, int]:
        return await self._records.queue_depth(project_id)

    async def get(self, job_id: UUID) -> JobRecord | None:
        return await self._records.get(job_id)

    async def stop(self) -> int:
        return await self._deliveries.stop()

    async def _landed(self, operation: str, job_id: UUID, written: bool) -> bool:
        """The delivery is settled whether or not the write landed: a refused write
        means it is stale."""
        if not written:
            self._logger.warning("queue.write_refused", operation=operation, job_id=str(job_id))
        await self._deliveries.settle_held(job_id)
        await self._relay.flush_soon()
        return written

    async def _read(self, delivery: AmqpDeliveryInterface, project_id: UUID) -> JobDispatch | None:
        try:
            dispatch = JobDispatch.job_dispatch_codec().from_bytes(delivery.body)
            if dispatch.project_id != project_id:
                raise MalformedDispatch(f"a dispatch for project {dispatch.project_id}")
        except MalformedDispatch as exc:
            await delivery.dead_letter()
            self._logger.warning("queue.malformed_dispatch", error=str(exc))
            return None
        return dispatch

    async def _missed(self, delivery: AmqpDeliveryInterface, dispatch: JobDispatch) -> bool:
        """Settle a delivery that claimed nothing; False when the claim should stop."""
        decision = self._policy.decide(
            await self._records.snapshot(dispatch.job_id),
            dispatch.dispatch_seq,
            self._clock.now(),
        )
        if decision.verdict is DispatchVerdict.REDELAY and decision.not_before is not None:
            try:
                await self._relay.publish(
                    dataclasses.replace(dispatch, not_before=decision.not_before)
                )
            except Exception as exc:
                await delivery.abandon()
                self._step_failed("redelay", exc)
                return False
        await delivery.complete()
        self._logger.info(
            "queue.dispatch_missed",
            job_id=str(dispatch.job_id),
            verdict=decision.verdict.value,
            reason=decision.reason,
        )
        return True

    async def _drain_dead(self) -> tuple[int, int]:
        parked = malformed = 0
        for _ in range(self._settings.dead_drain_batch):
            delivery = await self._client.get(self._names.dead_queue())
            if delivery is None:
                break
            try:
                dispatch = JobDispatch.job_dispatch_codec().from_bytes(delivery.body)
            except MalformedDispatch as exc:
                malformed += 1
                self._logger.warning(
                    "queue.malformed_dead_letter", error=str(exc), body=repr(delivery.body[:200])
                )
            else:
                parked += await self._records.park_dead_letter(
                    dispatch, delivery_limit=self._settings.delivery_limit
                )
            await delivery.complete()
        return parked, malformed

    def _step_failed(self, step: str, exc: Exception) -> None:
        self._logger.warning("queue.step_failed", step=step, error=f"{type(exc).__name__}: {exc}")
