# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""ADR-0046 §3's dead-letter answers: a poison message is answered once, terminally.

A dead-lettered message never reaches a seat host or a router again, so without this whoever
waits on its `reply_to` hears nothing. The consumers are not exclusive: the answer is terminal
and idempotent, so sub-doctrine 8.c's single instance does not apply here.
"""

from __future__ import annotations

from collections.abc import Sequence

import structlog

from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.logger_interface import LoggerInterface
from vibey.domain.engine.contracts.malformed_run_message import MalformedRunMessage
from vibey.domain.engine.contracts.route_request import RouteRequest
from vibey.domain.engine.contracts.run_request import RunRequest
from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.models.loop_measurement import LoopMeasurement
from vibey.domain.engine.models.measurement_subject import MeasurementSubject
from vibey.domain.engine.models.route_status import RouteStatus
from vibey.domain.engine.models.run_result import RunResult
from vibey.domain.engine.models.run_routed import RunRouted
from vibey.domain.engine.models.run_status import RunStatus
from vibey.domain.engine.services.interfaces.run_protocol_codec_interface import (
    RunProtocolCodecInterface,
)
from vibey.domain.engine.services.interfaces.run_queue_names_interface import (
    RunQueueNamesInterface,
)
from vibey.domain.engine.services.run_protocol import RunMessage
from vibey.infrastructure.bootstrap.models.amqp_properties import AmqpProperties
from vibey.infrastructure.bootstrap.services.interfaces.amqp_client_interface import (
    AmqpClientInterface,
)
from vibey.infrastructure.bootstrap.services.interfaces.amqp_delivery_interface import (
    AmqpDeliveryInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.loop_measurement_log_interface import (
    LoopMeasurementLogInterface,
)
from vibey.infrastructure.engine.services.interfaces.dead_letter_replier_interface import (
    DeadLetterReplierInterface,
)


class DeadLetterReplier(DeadLetterReplierInterface):
    """Consumes a loop's dead queues and answers DEAD_LETTERED."""

    def __init__(
        self,
        *,
        loop_id: Loop,
        amqp: AmqpClientInterface,
        names: RunQueueNamesInterface,
        codec: RunProtocolCodecInterface,
        seats: Sequence[str],
        clock: ClockInterface,
        measurements: LoopMeasurementLogInterface,
        logger: LoggerInterface | None = None,
    ) -> None:
        self._loop_id = loop_id
        self._amqp = amqp
        self._names = names
        self._codec = codec
        self._seats = tuple(seats)
        self._clock = clock
        self._measurements = measurements
        self._log: LoggerInterface = (
            logger if logger is not None else structlog.get_logger(__name__)
        )
        self._tags: list[str] = []

    async def start(self) -> None:
        queues = [self._names.intake_dead_queue(self._loop_id)]
        queues += [self._names.seat_dead_queue(self._loop_id, seat) for seat in self._seats]
        for queue in queues:
            self._tags.append(await self._amqp.consume(queue, prefetch=1, handler=self._answer))

    async def stop(self) -> None:
        tags, self._tags = self._tags, []
        for tag in tags:
            await self._amqp.cancel(tag)

    async def _answer(self, delivery: AmqpDeliveryInterface) -> None:
        try:
            message = self._codec.from_bytes(delivery.body)
        except MalformedRunMessage:
            # Unreadable poison: there is nothing to reply to, and requeueing loops it.
            await delivery.complete()
            return
        reply_to = delivery.properties.reply_to
        if reply_to is not None:
            answer = self._dead_answer(message)
            if answer is not None:
                await self._amqp.publish(
                    "",
                    reply_to,
                    self._codec.to_bytes(answer),
                    AmqpProperties(
                        correlation_id=delivery.properties.correlation_id,
                        type=type(answer).__name__,
                    ),
                    mandatory=False,
                )
        self._measurements.record(
            LoopMeasurement(
                loop_id=self._loop_id,
                subject=MeasurementSubject.DEAD_LETTER,
                at=self._clock.now(),
                seat=None,
                engine_id=None,
                model=None,
                outcome=type(message).__name__,
            )
        )
        self._log.warning(
            "run_dead_lettered", loop=self._loop_id.value, kind=type(message).__name__
        )
        await delivery.complete()

    def _dead_answer(self, message: RunMessage) -> RunMessage | None:
        """The terminal answer to a request; None for anything that expects none."""
        if isinstance(message, RouteRequest):
            return RunRouted(
                route_id=message.route_id,
                loop_id=self._loop_id,
                status=RouteStatus.DEAD_LETTERED,
                engine_id=None,
                seat=None,
                model=None,
                switched=False,
                reason="route request dead-lettered after repeated delivery",
                routed_at=self._clock.now(),
                route_ms=0.0,
                seat_depth=None,
                seat_oldest_wait_seconds=None,
            )
        if isinstance(message, RunRequest):
            return RunResult(
                run_id=message.run_id,
                status=RunStatus.DEAD_LETTERED,
                exit_code=None,
                meta_status=None,
                started_at=None,
                finished_at=self._clock.now(),
                detail="run request dead-lettered after repeated delivery",
                stdout=None,
                stderr=None,
                cached_at=None,
            )
        return None
