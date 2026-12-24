# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""One delivery of a surface lane (ADR-0047 sections 6 to 9).

Execute, reply, dead-letter what nobody would otherwise see, record, and only then
acknowledge, so a lane that dies part way repeats a record and never loses one (7.c).
"""

from __future__ import annotations

import os
from dataclasses import replace
from datetime import datetime

from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.logger_interface import LoggerInterface
from vibey.domain.engine.contracts.malformed_surface_message import MalformedSurfaceMessage
from vibey.domain.engine.contracts.surface_request import SurfaceRequest
from vibey.domain.engine.models.dead_letter_reason import DeadLetterReason
from vibey.domain.engine.models.idempotency_class import IdempotencyClass
from vibey.domain.engine.models.reply_status import ReplyStatus
from vibey.domain.engine.models.surface_dead_letter import SurfaceDeadLetter
from vibey.domain.engine.models.surface_name import SurfaceName
from vibey.domain.engine.models.surface_reply import SurfaceReply
from vibey.domain.engine.services.interfaces.surface_catalogue_interface import (
    SurfaceCatalogueInterface,
)
from vibey.domain.engine.services.interfaces.surface_protocol_codec_interface import (
    SurfaceProtocolCodecInterface,
)
from vibey.domain.engine.services.interfaces.surface_queue_names_interface import (
    SurfaceQueueNamesInterface,
)
from vibey.domain.engine.services.interfaces.surface_request_redactor_interface import (
    SurfaceRequestRedactorInterface,
)
from vibey.domain.engine.services.surface_catalogue import SurfaceCatalogue
from vibey.domain.engine.services.surface_protocol_codec import SurfaceProtocolCodec
from vibey.domain.engine.services.surface_request_redactor import SurfaceRequestRedactor
from vibey.infrastructure.bootstrap.models.amqp_properties import AmqpProperties
from vibey.infrastructure.bootstrap.services.interfaces.amqp_client_interface import (
    AmqpClientInterface,
)
from vibey.infrastructure.bootstrap.services.interfaces.amqp_delivery_interface import (
    AmqpDeliveryInterface,
)
from vibey.infrastructure.engine.models.operation_outcome import OperationOutcome
from vibey.infrastructure.engine.services.interfaces.surface_executor_interface import (
    SurfaceExecutorInterface,
)
from vibey.infrastructure.engine.services.interfaces.surface_lane_meter_interface import (
    SurfaceLaneMeterInterface,
)
from vibey.infrastructure.engine.services.interfaces.surface_ledger_recorder_interface import (
    SurfaceLedgerRecorderInterface,
)
from vibey.infrastructure.engine.services.interfaces.surface_request_dispatcher_interface import (
    SurfaceRequestDispatcherInterface,
)


class SurfaceRequestDispatcher(SurfaceRequestDispatcherInterface):
    """One lane's deliveries. One event loop owns it."""

    def __init__(
        self,
        *,
        surface: SurfaceName,
        client: AmqpClientInterface,
        names: SurfaceQueueNamesInterface,
        executor: SurfaceExecutorInterface,
        guarded: SurfaceExecutorInterface | None,
        recorder: SurfaceLedgerRecorderInterface,
        meter: SurfaceLaneMeterInterface,
        clock: ClockInterface,
        logger: LoggerInterface,
        instance: str,
        backend: str,
        started_at: datetime,
        codec: SurfaceProtocolCodecInterface | None = None,
        redactor: SurfaceRequestRedactorInterface | None = None,
        catalogue: SurfaceCatalogueInterface | None = None,
    ) -> None:
        self._catalogue = catalogue or SurfaceCatalogue()
        if guarded is None and any(
            spec.idempotency is IdempotencyClass.GUARDED
            for spec in self._catalogue.for_surface(surface)
        ):
            raise ValueError(
                f"the {surface.value} surface has guarded operations and needs a guarded executor"
            )
        self._surface = surface
        self._client = client
        self._names = names
        self._executor = executor
        self._guarded = guarded
        self._recorder = recorder
        self._meter = meter
        self._clock = clock
        self._logger = logger
        self._instance = instance
        self._backend = backend
        self._started_at = started_at
        self._codec = codec or SurfaceProtocolCodec()
        self._redactor = redactor or SurfaceRequestRedactor()
        # Every delivery of a request that is executing, the first one first.
        self._active: dict[str, list[AmqpDeliveryInterface]] = {}

    def active(self) -> int:
        return len(self._active)

    async def handle(self, delivery: AmqpDeliveryInterface) -> None:
        request = await self._accept(delivery)
        if request is None:
            return
        held = self._active.get(request.request_id)
        if held is not None:
            held.append(delivery)
            self._logger.info("surface.redelivery_while_active", **self._named(request))
            return
        held = self._active[request.request_id] = [delivery]
        try:
            outcome = await self._execute(request)
            await self._reply(delivery, request, outcome)
            if not await self._bury(delivery, request, outcome):
                for each in held:
                    await each.abandon()
                return
            await self._recorder.record_outcome(request, outcome, instance=self._instance)
            self._meter.observe(request, outcome)
            for each in held:
                await each.complete()
        finally:
            del self._active[request.request_id]

    async def _accept(self, delivery: AmqpDeliveryInterface) -> SurfaceRequest | None:
        """The delivery's request, or None once it has been dead-lettered as unusable."""
        try:
            request = self._codec.request_from_bytes(delivery.body)
        except MalformedSurfaceMessage:
            # The length only: an unreadable body may still carry a secret.
            self._logger.warning(
                "surface.request_malformed", surface=self._surface.value, bytes=len(delivery.body)
            )
        else:
            if request.surface is self._surface:
                return request
            self._logger.warning(
                "surface.request_wrong_surface",
                surface=self._surface.value,
                asked=request.surface.value,
            )
        self._meter.observe_malformed()
        await delivery.dead_letter()
        return None

    async def _execute(self, request: SurfaceRequest) -> OperationOutcome:
        if request.operation == SurfaceCatalogue.PING_OPERATION:
            now = self._clock.now()
            return OperationOutcome(
                ReplyStatus.OK,
                result={
                    "surface": self._surface.value,
                    "instance": self._instance,
                    "backend": self._backend,
                    "started_at": self._started_at.isoformat(),
                    "pid": os.getpid(),
                },
                started_at=now,
                finished_at=now,
            )
        spec = self._catalogue.get(request.surface, request.operation)
        executor = self._executor
        if spec.idempotency is IdempotencyClass.GUARDED and self._guarded is not None:
            executor = self._guarded
        try:
            return await executor.execute(request)
        except Exception as exc:
            # The type only: a backend's message can carry a credential.
            self._logger.error(
                "surface.executor_failed", error=type(exc).__name__, **self._named(request)
            )
            return OperationOutcome(
                ReplyStatus.ERROR,
                detail=type(exc).__name__,
                dead_reason=DeadLetterReason.FAILED,
                finished_at=self._clock.now(),
            )

    async def _reply(
        self,
        delivery: AmqpDeliveryInterface,
        request: SurfaceRequest,
        outcome: OperationOutcome,
    ) -> None:
        reply_to = delivery.properties.reply_to
        if not reply_to:
            return
        try:
            reply = SurfaceReply(
                request_id=request.request_id,
                op_id=request.op_id,
                status=outcome.status,
                result=outcome.result,
                detail=self._codec.clip(outcome.detail),
                replayed=outcome.replayed,
                instance=self._instance,
                finished_at=outcome.finished_at or self._clock.now(),
            )
            await self._client.publish(
                "",
                reply_to,
                self._codec.reply_to_bytes(reply),
                AmqpProperties(
                    correlation_id=request.request_id, type="surface.reply", delivery_mode=1
                ),
                mandatory=False,
                confirm=False,
            )
        except Exception as exc:
            # The caller times out; the work still has to be recorded and settled.
            self._logger.error(
                "surface.reply_failed", error=type(exc).__name__, **self._named(request)
            )

    async def _bury(
        self,
        delivery: AmqpDeliveryInterface,
        request: SurfaceRequest,
        outcome: OperationOutcome,
    ) -> bool:
        """Publish evidence of an outcome nobody would otherwise see. False when refused."""
        reason = outcome.dead_reason
        if reason is None:
            return True
        # An unknown outcome is kept even when a caller waits: only a person may grant it.
        if delivery.properties.reply_to and reason is not DeadLetterReason.OUTCOME_UNKNOWN:
            return True
        args, retained = self._redacted(request)
        dead = SurfaceDeadLetter(
            surface=request.surface,
            operation=request.operation,
            op_id=request.op_id,
            request_id=request.request_id,
            reason=reason,
            detail=self._codec.clip(outcome.detail),
            attempts=outcome.attempts,
            delivery_count=delivery.delivery_count,
            instance=self._instance,
            dead_lettered_at=self._clock.now(),
            request=self._codec.encode_request(replace(request, args=args)),
            retained=retained,
        )
        try:
            await self._client.publish(
                self._names.dead_exchange(),
                self._names.write_key(self._surface),
                self._codec.dead_to_bytes(dead),
                AmqpProperties(message_id=dead.message_id, type="surface.dead", delivery_mode=2),
                mandatory=True,
                confirm=True,
            )
        except Exception as exc:
            self._logger.error(
                "surface.dead_letter_failed", error=type(exc).__name__, **self._named(request)
            )
            return False
        return True

    def _redacted(self, request: SurfaceRequest) -> tuple[dict[str, object], bool]:
        spec = self._catalogue.get(request.surface, request.operation)
        try:
            redacted = self._redactor.for_dead_letter(spec, request.args)
        except (KeyError, TypeError, ValueError):
            # Arguments that do not fit the operation cannot be redacted one by one.
            return {"digest": self._redactor.digest(dict(request.args))}, False
        return dict(redacted.args), redacted.retained

    def _named(self, request: SurfaceRequest) -> dict[str, str]:
        return {
            "surface": self._surface.value,
            "operation": request.operation,
            "request_id": request.request_id,
        }
