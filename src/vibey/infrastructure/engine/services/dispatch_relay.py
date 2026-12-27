# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Drains `job_outbox` into the broker: at least once, stamped only after the confirm."""

import time
from datetime import timedelta

from vibey.application.engine.services.interfaces.logger_interface import LoggerInterface
from vibey.domain.engine.models.queue_rabbit_mq_config import QueueRabbitMqConfig
from vibey.domain.engine.services.job_dispatch import JobDispatch
from vibey.infrastructure.bootstrap.contracts.outbox_message import OutboxMessage
from vibey.infrastructure.bootstrap.repositories.async_outbox import AsyncOutbox
from vibey.infrastructure.bootstrap.services.async_outbox_drainer import AsyncOutboxDrainer
from vibey.infrastructure.engine.repositories.interfaces.dispatching_job_records_interface import (
    DispatchingJobRecordsInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_orm_interface import (
    PostgresOrmInterface,
)
from vibey.infrastructure.engine.services.interfaces.dispatch_publisher_interface import (
    DispatchPublisherInterface,
)
from vibey.infrastructure.engine.services.interfaces.dispatch_relay_interface import (
    DispatchRelayInterface,
)


class DispatchRelay(DispatchRelayInterface):
    def __init__(
        self,
        orm: PostgresOrmInterface,
        publisher: DispatchPublisherInterface,
        records: DispatchingJobRecordsInterface,
        settings: QueueRabbitMqConfig,
        logger: LoggerInterface,
    ) -> None:
        self._orm = orm
        self._publisher = publisher
        self._records = records
        self._settings = settings
        self._logger = logger

    async def publish(self, dispatch: JobDispatch) -> None:
        await self._publisher.publish(dispatch)

    async def drain(self, limit: int | None = None) -> int:
        """Reclaim what a crashed relay left, then publish a batch; returns the rows sent.
        A failed publish puts its row back with one more attempt."""
        started = time.monotonic()
        async with self._orm.autocommit() as conn:
            outbox = AsyncOutbox(conn, table="job_outbox", track_claims=True)
            reclaimed = await outbox.reclaim_stale(
                timedelta(seconds=self._settings.relay_reclaim_seconds)
            )
            drainer = AsyncOutboxDrainer(outbox, self._send)
            sent = await drainer.drain(limit or self._settings.relay_batch)
        self._logger.debug(
            "queue.relay_drained",
            sent=sent,
            reclaimed=reclaimed,
            elapsed_ms=round((time.monotonic() - started) * 1000, 3),
        )
        return sent

    async def flush_soon(self) -> None:
        """The fast path after a commit: the next drain covers whatever this misses."""
        try:
            await self.drain(self._settings.relay_flush_batch)
        except Exception as exc:
            self._logger.warning("queue.relay_failed", error=f"{type(exc).__name__}: {exc}")

    async def _send(self, message: OutboxMessage) -> None:
        dispatch = JobDispatch.job_dispatch_codec().decode(message.payload)
        await self._publisher.publish(dispatch)
        await self._records.mark_dispatched(dispatch.job_id, dispatch.dispatch_seq)
