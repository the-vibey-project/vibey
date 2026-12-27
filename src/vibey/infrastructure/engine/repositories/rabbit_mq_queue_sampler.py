# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Broker queue depths, measured (8.g, #662): one reading per configured RabbitMQ queue,
collected by the worker's ticker on the `[measure]` period."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from uuid import UUID, uuid4

from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.domain.engine.models.measured_outcome import MeasuredOutcome
from vibey.domain.engine.models.measured_subject import MeasuredSubject
from vibey.domain.engine.models.measurement import Measurement
from vibey.domain.engine.models.metric import Metric
from vibey.domain.engine.models.reading import Reading
from vibey.domain.engine.models.subject_kind import SubjectKind
from vibey.infrastructure.bootstrap.services.interfaces.amqp_client_interface import (
    AmqpClientInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.rabbit_mq_queue_sampler_interface import (
    RabbitMqQueueSamplerInterface,
)


class RabbitMqQueueSampler(RabbitMqQueueSamplerInterface):
    """Asks the broker how many messages are ready in each queue it was given."""

    def __init__(
        self,
        client: AmqpClientInterface,
        queues: Sequence[str],
        *,
        clock: ClockInterface,
        ids: Callable[[], UUID] = uuid4,
    ) -> None:
        self._client = client
        self._queues = tuple(dict.fromkeys(queue for queue in queues if queue))
        self._clock = clock
        self._ids = ids

    @property
    def name(self) -> str:
        return "rabbitmq"

    async def collect(self) -> tuple[Measurement, ...]:
        return tuple([await self._sample(queue) for queue in self._queues])

    async def _sample(self, queue: str) -> Measurement:
        readings: tuple[Reading, ...] = ()
        detail = ""
        try:
            depth = await self._client.queue_depth(queue)
        except Exception as exc:
            # One unreachable queue is recorded, and never hides the others.
            detail = f"{type(exc).__name__}: {exc}"
        else:
            if depth is None:
                detail = "the queue does not exist"
            else:
                readings = (Reading(Metric.DEPTH, depth),)
        now = self._clock.now()
        return Measurement(
            measurement_id=self._ids(),
            subject=MeasuredSubject(SubjectKind.QUEUE, f"rabbitmq.{queue}"),
            outcome=MeasuredOutcome.SAMPLED if readings else MeasuredOutcome.FAILED,
            started_at=now,
            ended_at=now,
            readings=readings,
            detail=detail[: Measurement.MAX_DETAIL_CHARS],
        )
