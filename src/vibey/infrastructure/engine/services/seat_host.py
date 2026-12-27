# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""ADR-0046 §3's seat host: one exclusive consumer per model (sub-doctrine 8.c).

It persists a result, then publishes it, then acknowledges. It never reads engine health or
classifies capacity (§2): an exit code travels back as it is. It never checks the model
runtime either: a runner whose backend is missing exits 78, which is returned unchanged.
The model and the environment come only from the loop's configuration, never from a message.
"""

from __future__ import annotations

from collections.abc import Mapping
from uuid import UUID

import structlog

from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.logger_interface import LoggerInterface
from vibey.domain.engine.contracts.malformed_run_message import MalformedRunMessage
from vibey.domain.engine.contracts.run_request import RunRequest
from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.models.loop_instance_refused import LoopInstanceRefused
from vibey.domain.engine.models.loop_measurement import LoopMeasurement
from vibey.domain.engine.models.measurement_subject import MeasurementSubject
from vibey.domain.engine.models.run_accepted import RunAccepted
from vibey.domain.engine.models.run_purpose import RunPurpose
from vibey.domain.engine.models.run_result import RunResult
from vibey.domain.engine.models.run_status import RunStatus
from vibey.domain.engine.services.interfaces.loop_config_interface import LoopConfigInterface
from vibey.domain.engine.services.interfaces.run_protocol_codec_interface import (
    RunProtocolCodecInterface,
)
from vibey.domain.engine.services.interfaces.run_queue_names_interface import (
    RunQueueNamesInterface,
)
from vibey.infrastructure.bootstrap.models.amqp_exclusive_consumer_refused import (
    AmqpExclusiveConsumerRefused,
)
from vibey.infrastructure.bootstrap.models.amqp_properties import AmqpProperties
from vibey.infrastructure.bootstrap.services.interfaces.amqp_client_interface import (
    AmqpClientInterface,
)
from vibey.infrastructure.bootstrap.services.interfaces.amqp_delivery_interface import (
    AmqpDeliveryInterface,
)
from vibey.infrastructure.engine.models.active_run import ActiveRun
from vibey.infrastructure.engine.repositories.interfaces.loop_measurement_log_interface import (
    LoopMeasurementLogInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.run_result_store_interface import (
    RunResultStoreInterface,
)
from vibey.infrastructure.engine.services.interfaces.local_run_executor_interface import (
    LocalRunExecutorInterface,
)
from vibey.infrastructure.engine.services.interfaces.seat_host_interface import SeatHostInterface
from vibey.infrastructure.engine.services.local_endpoint_environment import (
    LocalEndpointEnvironment,
)
from vibey.infrastructure.engine.services.local_engines import LocalEngines


class SeatHost(SeatHostInterface):
    """Consumes one seat queue exclusively and runs what arrives on it."""

    def __init__(
        self,
        *,
        loop_id: Loop,
        seat: str,
        model: str | None,
        amqp: AmqpClientInterface,
        names: RunQueueNamesInterface,
        codec: RunProtocolCodecInterface,
        executor: LocalRunExecutorInterface,
        results: RunResultStoreInterface,
        config: LoopConfigInterface,
        environ: Mapping[str, str],
        clock: ClockInterface,
        instance: str,
        measurements: LoopMeasurementLogInterface,
        prefetch: int,
        logger: LoggerInterface | None = None,
    ) -> None:
        if loop_id is Loop.SOVEREIGNLOOP and model is None:
            raise ValueError("a sovereignloop seat host needs the model its seat carries")
        if prefetch < 1:
            raise ValueError("prefetch must be at least 1")
        self._loop_id = loop_id
        self._seat = seat
        self._model = model
        self._amqp = amqp
        self._names = names
        self._codec = codec
        self._executor = executor
        self._results = results
        self._config = config
        self._environ = environ
        self._clock = clock
        self._instance = instance
        self._measurements = measurements
        self._prefetch = prefetch
        self._log: LoggerInterface = (
            logger if logger is not None else structlog.get_logger(__name__)
        )
        # Validates the slug: an invalid or reserved seat name fails here, at construction.
        self._queue = names.seat_queue(loop_id, seat)
        self._tag: str | None = None
        self._active: dict[UUID, ActiveRun] = {}

    @property
    def loop_id(self) -> Loop:
        return self._loop_id

    @property
    def seat(self) -> str:
        return self._seat

    @property
    def model(self) -> str | None:
        return self._model

    @property
    def consuming(self) -> bool:
        return self._tag is not None

    async def declare(self) -> None:
        key = self._names.seat_key(self._loop_id, self._seat)
        await self._amqp.declare_exchange(self._names.runs_exchange(), "direct")
        await self._amqp.declare_exchange(self._names.dead_exchange(), "direct")
        await self._amqp.declare_queue(
            self._queue,
            arguments=self._names.queue_arguments(
                dead_key=key,
                delivery_limit=self._config.delivery_limit,
                consumer_timeout_seconds=self._config.consumer_timeout_seconds,
            ),
        )
        await self._amqp.bind(self._queue, self._names.runs_exchange(), key)
        dead = self._names.seat_dead_queue(self._loop_id, self._seat)
        await self._amqp.declare_queue(dead, arguments={"x-queue-type": "quorum"})
        await self._amqp.bind(dead, self._names.dead_exchange(), key)

    async def consume(self) -> None:
        if self._tag is not None:
            return
        try:
            self._tag = await self._amqp.consume(
                self._queue, prefetch=self._prefetch, handler=self.handle, exclusive=True
            )
        except AmqpExclusiveConsumerRefused as exc:
            raise LoopInstanceRefused(self._queue) from exc
        self._log.info(
            "seat_consuming",
            loop=self._loop_id.value,
            seat=self._seat,
            model=self._model,
            prefetch=self._prefetch,
            instance=self._instance,
        )

    async def cancel(self) -> None:
        tag, self._tag = self._tag, None
        if tag is not None:
            await self._amqp.cancel(tag)
            self._log.info("seat_cancelled", loop=self._loop_id.value, seat=self._seat)

    async def start(self) -> None:
        await self.declare()
        await self.consume()

    async def handle(self, delivery: AmqpDeliveryInterface) -> None:
        """The consumer callback for one delivery of the seat queue. Public so a test
        can hand it a second delivery while a first is still running, which the
        in-memory broker (one push at a time per queue) cannot do."""
        try:
            message = self._codec.from_bytes(delivery.body)
        except MalformedRunMessage as exc:
            await self._dead_letter(delivery, f"malformed: {exc}")
            return
        if not isinstance(message, RunRequest) or message.loop_id != self._loop_id:
            await self._dead_letter(delivery, f"not a {self._loop_id.value} run request")
            return
        request = message
        # Safety first: the persisted result is read from a path the message chose, so
        # `cwd` is checked against the loop's root before the filesystem is touched.
        reason = self._executor.reason_to_reject(request)
        if reason is not None:
            await self._reject(delivery, request, reason)
            return
        stored = self._results.read(request.cwd, request.run_id)
        if stored is not None:
            await self._reply(delivery, request.run_id, stored)
            await delivery.complete()
            self._log.info("seat_result_republished", seat=self._seat, run_id=str(request.run_id))
            return
        if self._clock.now() > request.start_by:
            await self._reject(delivery, request, "not started before start_by")
            return
        await self._run(delivery, request)

    async def _run(self, delivery: AmqpDeliveryInterface, request: RunRequest) -> None:
        try:
            overlay = self._environment_for(request.engine_id)
        except ConfigError as exc:
            await self._reject(delivery, request, f"loop environment is misconfigured: {exc}")
            return
        started_at = self._clock.now()
        entry = ActiveRun(request=request, delivery=delivery, started_at=started_at)
        self._active[request.run_id] = entry
        try:
            try:
                run = await self._executor.start(request, env_overlay=overlay)
            except OSError as exc:
                await self._reject(
                    entry.delivery, request, f"could not start {request.engine_id}: {exc}"
                )
                return
            entry.run = run
            queued = max(0.0, (started_at - request.requested_at).total_seconds())
            await self._reply(
                entry.delivery,
                request.run_id,
                RunAccepted(
                    run_id=request.run_id,
                    loop_id=self._loop_id,
                    engine_id=request.engine_id,
                    seat=self._seat,
                    model=self._model,
                    instance=self._instance,
                    pid=run.pid,
                    started_at=started_at,
                    queued_seconds=queued,
                ),
            )
            self._log.info(
                "seat_run_started",
                seat=self._seat,
                run_id=str(request.run_id),
                engine=request.engine_id,
                pid=run.pid,
            )
            exit_code = await run.wait(float(request.deadline_seconds))
            if exit_code is None:
                await run.stop(float(self._config.supersede_grace_seconds))
                status = RunStatus.DEADLINE_EXCEEDED
                detail = f"run exceeded its deadline of {request.deadline_seconds}s"
            else:
                status = RunStatus.EXITED
                detail = ""
            stdout, stderr = run.output()
            finished_at = self._clock.now()
            result = RunResult(
                run_id=request.run_id,
                status=status,
                exit_code=exit_code,
                meta_status=run.meta_status(),
                started_at=started_at,
                finished_at=finished_at,
                detail=detail,
                stdout=stdout,
                stderr=stderr,
                cached_at=None,
            )
            await self._finish(entry.delivery, request, result)
            self._measurements.record(
                LoopMeasurement(
                    loop_id=self._loop_id,
                    subject=MeasurementSubject.RUN,
                    at=finished_at,
                    seat=self._seat,
                    engine_id=request.engine_id,
                    model=self._model,
                    latency_ms=(finished_at - started_at).total_seconds() * 1000,
                    waited_seconds=queued,
                    outcome=f"{status.value}:{exit_code}",
                )
            )
        finally:
            self._active.pop(request.run_id, None)

    async def _reject(
        self, delivery: AmqpDeliveryInterface, request: RunRequest, detail: str
    ) -> None:
        finished_at = self._clock.now()
        result = RunResult(
            run_id=request.run_id,
            status=RunStatus.REJECTED,
            exit_code=None,
            meta_status=None,
            started_at=None,
            finished_at=finished_at,
            detail=detail,
            stdout=None,
            stderr=None,
            cached_at=None,
        )
        # Never persisted: the caller may retry the same run id later.
        await self._reply(delivery, request.run_id, result)
        await delivery.complete()
        self._measurements.record(
            LoopMeasurement(
                loop_id=self._loop_id,
                subject=MeasurementSubject.REJECT,
                at=finished_at,
                seat=self._seat,
                engine_id=request.engine_id,
                model=self._model,
                outcome=detail,
            )
        )
        self._log.info(
            "seat_run_rejected", seat=self._seat, run_id=str(request.run_id), detail=detail
        )

    async def _finish(
        self, delivery: AmqpDeliveryInterface, request: RunRequest, result: RunResult
    ) -> None:
        # Persist, then publish, then acknowledge: a crash at any point leaves a
        # redelivery that re-sends the persisted result, or one that runs again.
        if request.purpose is RunPurpose.RUN:
            self._results.write(request.cwd, result)
        await self._reply(delivery, request.run_id, result)
        await delivery.complete()
        self._log.info(
            "seat_run_finished",
            seat=self._seat,
            run_id=str(request.run_id),
            status=result.status.value,
            exit_code=result.exit_code,
        )

    async def _reply(
        self,
        delivery: AmqpDeliveryInterface,
        run_id: UUID,
        message: RunAccepted | RunResult,
    ) -> None:
        reply_to = delivery.properties.reply_to
        if reply_to is None:
            return
        # The default exchange routes to the queue named `reply_to`. Not mandatory: a
        # caller that has gone away must not keep the run from being acknowledged.
        await self._amqp.publish(
            "",
            reply_to,
            self._codec.to_bytes(message),
            AmqpProperties(correlation_id=str(run_id), type=type(message).__name__),
            mandatory=False,
        )

    async def _dead_letter(self, delivery: AmqpDeliveryInterface, reason: str) -> None:
        await delivery.dead_letter()
        self._log.warning(
            "seat_request_dead_lettered",
            loop=self._loop_id.value,
            seat=self._seat,
            reason=reason,
        )

    def _environment_for(self, engine_id: str) -> dict[str, str]:
        """What this run gets on top of the loop's own environment. Only the loop's
        configuration sets it, never a message (ADR-0046, Security impact)."""
        if self._loop_id is not Loop.SOVEREIGNLOOP or self._model is None:
            return {}
        try:
            engine = EngineId(engine_id)
        except ValueError:
            return {}
        overlay = LocalEndpointEnvironment(self._environ, model=self._model).overlay_for(engine)
        variables = LocalEngines.RUNNER_VARIABLES.get(engine)
        if variables is not None:
            # The seat's model always wins over an inherited runner model variable.
            overlay[variables.model] = self._model
        return overlay
