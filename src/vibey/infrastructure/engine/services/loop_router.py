# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""ADR-0046 §3's router: one per loop, consuming its intake exclusively (sub-doctrine 8.c).

It routes each route id once and stores the answer, so a redelivery never advances the round
robin twice. It reads no database, never reads engine health and never classifies capacity
(§2). `time.monotonic` measures only `route_ms`; every decision reads the injected clock.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Mapping
from datetime import datetime

import structlog

from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.logger_interface import LoggerInterface
from vibey.domain.engine.contracts.malformed_run_message import MalformedRunMessage
from vibey.domain.engine.contracts.route_request import RouteRequest
from vibey.domain.engine.contracts.run_request import RunRequest
from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.models.loop_instance_refused import LoopInstanceRefused
from vibey.domain.engine.models.loop_measurement import LoopMeasurement
from vibey.domain.engine.models.measurement_subject import MeasurementSubject
from vibey.domain.engine.models.model_declaration import ModelDeclaration
from vibey.domain.engine.models.residency import Residency
from vibey.domain.engine.models.route_candidate import RouteCandidate
from vibey.domain.engine.models.route_status import RouteStatus
from vibey.domain.engine.models.run_result import RunResult
from vibey.domain.engine.models.run_routed import RunRouted
from vibey.domain.engine.models.run_status import RunStatus
from vibey.domain.engine.services.interfaces.loop_config_interface import LoopConfigInterface
from vibey.domain.engine.services.interfaces.residency_policy_interface import (
    ResidencyPolicyInterface,
)
from vibey.domain.engine.services.interfaces.run_protocol_codec_interface import (
    RunProtocolCodecInterface,
)
from vibey.domain.engine.services.interfaces.run_queue_names_interface import (
    RunQueueNamesInterface,
)
from vibey.domain.engine.services.interfaces.seat_chooser_interface import SeatChooserInterface
from vibey.domain.engine.services.run_protocol import RunMessage
from vibey.domain.engine.services.seat_choice import SeatChoice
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
from vibey.infrastructure.engine.repositories.interfaces.loop_cursor_store_interface import (
    LoopCursorStoreInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.loop_measurement_log_interface import (
    LoopMeasurementLogInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.route_store_interface import (
    RouteStoreInterface,
)
from vibey.infrastructure.engine.services.interfaces.loop_router_interface import (
    LoopRouterInterface,
)
from vibey.infrastructure.engine.services.interfaces.seat_backlog_interface import (
    SeatBacklogInterface,
)


class LoopRouter(LoopRouterInterface):
    """Declares a loop's topology and answers each route request on its intake."""

    def __init__(
        self,
        *,
        loop_id: Loop,
        amqp: AmqpClientInterface,
        names: RunQueueNamesInterface,
        codec: RunProtocolCodecInterface,
        config: LoopConfigInterface,
        seats: Mapping[str, str],
        adapters: frozenset[str],
        default_adapter: str,
        routes: RouteStoreInterface,
        cursors: LoopCursorStoreInterface,
        chooser: SeatChooserInterface,
        residency: ResidencyPolicyInterface,
        declarations: tuple[ModelDeclaration, ...],
        default_model: str | None,
        resident_model: Callable[[], str | None],
        backlog: SeatBacklogInterface,
        measurements: LoopMeasurementLogInterface,
        clock: ClockInterface,
        logger: LoggerInterface | None = None,
    ) -> None:
        if default_adapter not in adapters:
            raise ValueError(
                f"the default adapter {default_adapter} is not an adapter of {loop_id.value}"
            )
        self._loop_id = loop_id
        self._amqp = amqp
        self._names = names
        self._codec = codec
        self._config = config
        self._seats = seats
        self._adapters = adapters
        self._default_adapter = default_adapter
        self._routes = routes
        self._cursors = cursors
        self._chooser = chooser
        self._residency = residency
        self._declarations = declarations
        self._default_model = default_model
        self._resident_model = resident_model
        self._backlog = backlog
        self._measurements = measurements
        self._clock = clock
        self._log: LoggerInterface = (
            logger if logger is not None else structlog.get_logger(__name__)
        )
        self._intake = names.intake_queue(loop_id)
        self._tag: str | None = None

    async def start(self) -> None:
        names, loop = self._names, self._loop_id
        await self._amqp.declare_exchange(names.runs_exchange(), "direct")
        await self._amqp.declare_exchange(names.dead_exchange(), "direct")
        await self._amqp.declare_exchange(names.control_exchange(), "topic")
        await self._declare_pair(
            self._intake, names.intake_dead_queue(loop), names.intake_key(loop)
        )
        for seat in self._seats:
            await self._declare_pair(
                names.seat_queue(loop, seat),
                names.seat_dead_queue(loop, seat),
                names.seat_key(loop, seat),
            )
        await self._amqp.declare_queue(names.probe_queue(loop))
        await self._amqp.bind(names.probe_queue(loop), names.runs_exchange(), names.probe_key(loop))
        try:
            self._tag = await self._amqp.consume(
                self._intake,
                prefetch=self._config.router_prefetch,
                handler=self.handle,
                exclusive=True,
            )
        except AmqpExclusiveConsumerRefused as exc:
            raise LoopInstanceRefused(self._intake) from exc
        self._log.info(
            "router_started",
            loop=loop.value,
            seats=list(self._seats),
            prefetch=self._config.router_prefetch,
        )

    async def stop(self) -> None:
        tag, self._tag = self._tag, None
        if tag is not None:
            await self._amqp.cancel(tag)
            self._log.info("router_stopped", loop=self._loop_id.value)

    async def route(self, request: RouteRequest) -> RunRouted:
        began = time.monotonic()
        now = self._clock.now()
        asked = [candidate.engine_id for candidate in request.candidates]
        if request.pin is not None:
            asked.append(request.pin)
        outside = [engine for engine in asked if engine not in self._adapters]
        if outside:
            reason = f"engine {outside[0]} is not an adapter of {self._loop_id.value}"
            return await self._unroutable(request, reason, began=began, now=now)
        model: str | None = None
        switched = False
        reason = ""
        candidates = request.candidates
        if self._loop_id is Loop.SOVEREIGNLOOP:
            residency = self._residency.choose(
                resident=self._resident_model(),
                default=self._default_model,
                declared=self._declarations,
                model_pin=request.model_pin,
                min_context=request.min_context,
            )
            if residency is None:
                return await self._unroutable(
                    request, Residency.UNROUTABLE_NO_MODEL, began=began, now=now
                )
            model, switched, reason = residency.model, residency.switched, residency.reason
        else:
            # A paid seat is its adapter: the round robin is offered only adapters with a
            # declared seat. A pin stays offered, so the refusal below can name its seat.
            candidates = tuple(
                c for c in candidates if c.engine_id in self._seats or c.engine_id == request.pin
            )
        decision = self._chooser.choose(
            loop_id=self._loop_id,
            candidates=candidates,
            cursors=self._cursors.load(request.project_id),
            model=model,
            pin=request.pin,
            default_adapter=self._default_adapter,
        )
        if decision.choice is None:
            return await self._unroutable(request, decision.reason, began=began, now=now)
        if decision.choice.seat not in self._seats:
            reason = f"seat {decision.choice.seat} is not declared by {self._loop_id.value}"
            return await self._unroutable(request, reason, began=began, now=now)
        return await self._settle(
            request,
            decision.choice,
            reason=reason or decision.reason,
            model=model,
            switched=switched,
            began=began,
            now=now,
        )

    async def handle(self, delivery: AmqpDeliveryInterface) -> None:
        """The intake consumer callback."""
        try:
            message = self._codec.from_bytes(delivery.body)
        except MalformedRunMessage as exc:
            await self._dead_letter(delivery, f"malformed: {exc}")
            return
        if isinstance(message, RouteRequest) and message.loop_id == self._loop_id:
            await self._answer_route(delivery, message)
            return
        if isinstance(message, RunRequest) and message.loop_id == self._loop_id:
            await self._forward(delivery, message)
            return
        await self._dead_letter(delivery, f"not a {self._loop_id.value} route or run request")

    async def _declare_pair(self, queue: str, dead: str, key: str) -> None:
        await self._amqp.declare_queue(
            queue,
            arguments=self._names.queue_arguments(
                dead_key=key,
                delivery_limit=self._config.delivery_limit,
                consumer_timeout_seconds=self._config.consumer_timeout_seconds,
            ),
        )
        await self._amqp.bind(queue, self._names.runs_exchange(), key)
        await self._amqp.declare_queue(dead, arguments={"x-queue-type": "quorum"})
        await self._amqp.bind(dead, self._names.dead_exchange(), key)

    async def _unroutable(
        self, request: RouteRequest, reason: str, *, began: float, now: datetime
    ) -> RunRouted:
        return await self._settle(
            request, None, reason=reason, model=None, switched=False, began=began, now=now
        )

    async def _settle(
        self,
        request: RouteRequest,
        choice: SeatChoice | None,
        *,
        reason: str,
        model: str | None,
        switched: bool,
        began: float,
        now: datetime,
    ) -> RunRouted:
        depth: int | None = None
        oldest: float | None = None
        if choice is not None:
            depth = await self._amqp.queue_depth(self._names.seat_queue(self._loop_id, choice.seat))
            self._backlog.trim(choice.seat, depth or 0)
            oldest = self._backlog.oldest_wait_seconds(choice.seat, now)
        routed = RunRouted(
            route_id=request.route_id,
            loop_id=self._loop_id,
            status=RouteStatus.UNROUTABLE if choice is None else RouteStatus.ROUTED,
            engine_id=None if choice is None else choice.engine_id,
            seat=None if choice is None else choice.seat,
            model=None if choice is None else model,
            switched=choice is not None and switched,
            reason=reason,
            routed_at=now,
            route_ms=(time.monotonic() - began) * 1000,
            seat_depth=depth,
            seat_oldest_wait_seconds=oldest,
        )
        stored = self._routes.create_once(routed)
        if choice is not None and stored == routed:
            # After the route is stored, never before: a redelivered route never advances
            # the round robin twice, and a crash in between only misses one advance.
            self._cursors.save(request.project_id, choice.cursors)
        self._measurements.record(
            LoopMeasurement(
                loop_id=self._loop_id,
                subject=MeasurementSubject.ROUTE,
                at=now,
                seat=stored.seat,
                engine_id=stored.engine_id,
                model=stored.model,
                latency_ms=stored.route_ms,
                queue_depth=stored.seat_depth,
                waited_seconds=stored.seat_oldest_wait_seconds,
                outcome=stored.status.value,
            )
        )
        return stored

    async def _answer_route(self, delivery: AmqpDeliveryInterface, request: RouteRequest) -> None:
        stored = self._routes.get(request.route_id)
        if stored is None:
            stored = await self.route(request)
        else:
            self._log.info("route_resent", loop=self._loop_id.value, route_id=str(request.route_id))
        await self._reply(delivery, str(request.route_id), stored)
        await delivery.complete()

    async def _forward(self, delivery: AmqpDeliveryInterface, request: RunRequest) -> None:
        """Republish the exact bytes to the request's seat, or answer UNROUTABLE."""
        seat = self._seat_for(request)
        if seat is None:
            result = RunResult(
                run_id=request.run_id,
                status=RunStatus.UNROUTABLE,
                exit_code=None,
                meta_status=None,
                started_at=None,
                finished_at=self._clock.now(),
                detail=(
                    f"no route or pinned seat for run {request.run_id} on {self._loop_id.value}"
                ),
                stdout=None,
                stderr=None,
                cached_at=None,
            )
            await self._reply(delivery, str(request.run_id), result)
            await delivery.complete()
            self._log.info(
                "run_unroutable",
                loop=self._loop_id.value,
                run_id=str(request.run_id),
                detail=result.detail,
            )
            return
        self._backlog.forwarded(seat, request.run_id, self._clock.now())
        await self._amqp.publish(
            self._names.runs_exchange(),
            self._names.seat_key(self._loop_id, seat),
            delivery.body,
            delivery.properties,
            mandatory=True,
        )
        await delivery.complete()
        self._log.info(
            "run_forwarded", loop=self._loop_id.value, run_id=str(request.run_id), seat=seat
        )

    def _seat_for(self, request: RunRequest) -> str | None:
        """The stored route's seat, else the seat this loop picks for the pinned engine.

        A pinned run is not a rotation decision: no cursor is read or saved. A route this
        router no longer holds falls through to the pin, so pruning strands no redelivery.
        """
        if request.route_id is not None:
            routed = self._routes.get(request.route_id)
            if (
                routed is not None
                and routed.status is RouteStatus.ROUTED
                and routed.engine_id == request.engine_id
            ):
                return routed.seat
        if request.engine_id not in self._adapters:
            return None
        model: str | None = None
        if self._loop_id is Loop.SOVEREIGNLOOP:
            residency = self._residency.choose(
                resident=self._resident_model(),
                default=self._default_model,
                declared=self._declarations,
                model_pin=request.model_pin,
                min_context=None,
            )
            if residency is None:
                return None
            model = residency.model
        decision = self._chooser.choose(
            loop_id=self._loop_id,
            candidates=(RouteCandidate(request.engine_id, 1),),
            cursors=(),
            model=model,
            pin=request.engine_id,
            default_adapter=self._default_adapter,
        )
        if decision.choice is None or decision.choice.seat not in self._seats:
            return None
        return decision.choice.seat

    async def _reply(
        self, delivery: AmqpDeliveryInterface, correlation_id: str, message: RunMessage
    ) -> None:
        reply_to = delivery.properties.reply_to
        if reply_to is None:
            return
        await self._amqp.publish(
            "",
            reply_to,
            self._codec.to_bytes(message),
            AmqpProperties(correlation_id=correlation_id, type=type(message).__name__),
            mandatory=False,
        )

    async def _dead_letter(self, delivery: AmqpDeliveryInterface, reason: str) -> None:
        await delivery.dead_letter()
        self._log.warning("router_message_dead_lettered", loop=self._loop_id.value, reason=reason)
