# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""ADR-0046 §4's "probes never thrash": a probe never forces a model switch twice.

The first probe of a model always runs; a later one runs only while that model is resident, and
is otherwise answered from the last real result, marked `cached_at`. A probe runs through the
same submit path as any other run, so there is no second request/reply mechanism (10.e).
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import replace

import structlog

from vibey.application.engine.models.engine_queue_saturated import EngineQueueSaturated
from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.logger_interface import LoggerInterface
from vibey.domain.engine.contracts.malformed_run_message import MalformedRunMessage
from vibey.domain.engine.contracts.run_request import RunRequest
from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.models.loop_measurement import LoopMeasurement
from vibey.domain.engine.models.measurement_subject import MeasurementSubject
from vibey.domain.engine.models.run_purpose import RunPurpose
from vibey.domain.engine.models.run_result import RunResult
from vibey.domain.engine.models.run_status import RunStatus
from vibey.domain.engine.services.interfaces.run_protocol_codec_interface import (
    RunProtocolCodecInterface,
)
from vibey.domain.engine.services.interfaces.run_queue_names_interface import (
    RunQueueNamesInterface,
)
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
from vibey.infrastructure.engine.services.interfaces.probe_cache_interface import (
    ProbeCacheInterface,
)
from vibey.infrastructure.engine.services.interfaces.probe_consumer_interface import (
    ProbeConsumerInterface,
)


class ProbeConsumer(ProbeConsumerInterface):
    """Consumes the probe queue, one probe at a time."""

    def __init__(
        self,
        *,
        loop_id: Loop,
        amqp: AmqpClientInterface,
        names: RunQueueNamesInterface,
        codec: RunProtocolCodecInterface,
        submit: Callable[[RunRequest], Awaitable[RunResult]],
        resident_model: Callable[[], str | None],
        cache: ProbeCacheInterface,
        clock: ClockInterface,
        measurements: LoopMeasurementLogInterface,
        logger: LoggerInterface | None = None,
    ) -> None:
        self._loop_id = loop_id
        self._amqp = amqp
        self._names = names
        self._codec = codec
        self._submit = submit
        self._resident_model = resident_model
        self._probe_cache = cache
        self._clock = clock
        self._measurements = measurements
        self._log: LoggerInterface = (
            logger if logger is not None else structlog.get_logger(__name__)
        )
        self._tag: str | None = None

    async def start(self) -> None:
        queue = self._names.probe_queue(self._loop_id)
        await self._amqp.declare_exchange(self._names.runs_exchange(), "direct")
        await self._amqp.declare_queue(queue)
        await self._amqp.bind(
            queue, self._names.runs_exchange(), self._names.probe_key(self._loop_id)
        )
        # Prefetch 1: two probes never compete for the one resident model.
        self._tag = await self._amqp.consume(queue, prefetch=1, handler=self._handle)

    async def stop(self) -> None:
        tag, self._tag = self._tag, None
        if tag is not None:
            await self._amqp.cancel(tag)

    async def _handle(self, delivery: AmqpDeliveryInterface) -> None:
        try:
            message = self._codec.from_bytes(delivery.body)
        except MalformedRunMessage:
            await delivery.complete()
            return
        if not isinstance(message, RunRequest) or message.purpose is not RunPurpose.PROBE:
            await delivery.complete()
            return
        sovereign = self._loop_id is Loop.SOVEREIGNLOOP
        model = message.model_pin if sovereign else None
        started = self._clock.now()
        cached = self._probe_cache.get(message.engine_id, model)
        if cached is None or not sovereign or model == self._resident_model():
            result, outcome = await self._run(message, model)
        else:
            result = replace(cached, run_id=message.run_id, cached_at=started)
            outcome = f"cached:{cached.status.value}"
        await self._reply(delivery, result)
        await delivery.complete()
        self._measurements.record(
            LoopMeasurement(
                loop_id=self._loop_id,
                subject=MeasurementSubject.PROBE,
                at=started,
                seat=None,
                engine_id=message.engine_id,
                model=model,
                latency_ms=(self._clock.now() - started).total_seconds() * 1000,
                outcome=outcome,
            )
        )

    async def _run(self, request: RunRequest, model: str | None) -> tuple[RunResult, str]:
        try:
            result = await self._submit(request)
        except EngineQueueSaturated as exc:
            # Answered, so the one-at-a-time queue never wedges; never cached, since no
            # probe ran.
            self._log.warning(
                "probe_not_accepted", loop=self._loop_id.value, run_id=str(request.run_id)
            )
            refused = RunResult(
                run_id=request.run_id,
                status=RunStatus.REJECTED,
                exit_code=None,
                meta_status=None,
                started_at=None,
                finished_at=self._clock.now(),
                detail=str(exc),
                stdout=None,
                stderr=None,
                cached_at=None,
            )
            return refused, f"refused:{refused.status.value}"
        self._probe_cache.record(request.engine_id, model, result)
        return result, f"ran:{result.status.value}"

    async def _reply(self, delivery: AmqpDeliveryInterface, result: RunResult) -> None:
        reply_to = delivery.properties.reply_to
        if reply_to is None:
            return
        await self._amqp.publish(
            "",
            reply_to,
            self._codec.to_bytes(result),
            AmqpProperties(correlation_id=str(result.run_id), type=type(result).__name__),
            mandatory=False,
        )
