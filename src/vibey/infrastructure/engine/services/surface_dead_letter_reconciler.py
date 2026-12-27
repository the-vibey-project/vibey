# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The park (ADR-0047 section 9; sub-doctrine 8.f: never retried forever, never dropped).

The dead queue holds the lane's own evidence and messages the broker dead-lettered. Each
becomes one row, and only then is it acknowledged, which removes the value from the broker.
"""

from __future__ import annotations

import hashlib
from dataclasses import replace

from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.logger_interface import LoggerInterface
from vibey.domain.engine.contracts.malformed_surface_message import MalformedSurfaceMessage
from vibey.domain.engine.contracts.surface_request import SurfaceRequest
from vibey.domain.engine.models.dead_letter_reason import DeadLetterReason
from vibey.domain.engine.models.idempotency_class import IdempotencyClass
from vibey.domain.engine.models.surface_caller import SurfaceCaller
from vibey.domain.engine.models.surface_dead_letter import SurfaceDeadLetter
from vibey.domain.engine.models.surface_name import SurfaceName
from vibey.domain.engine.models.surfaces_config import SurfacesConfig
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
from vibey.infrastructure.bootstrap.services.interfaces.amqp_client_interface import (
    AmqpClientInterface,
)
from vibey.infrastructure.bootstrap.services.interfaces.amqp_delivery_interface import (
    AmqpDeliveryInterface,
)
from vibey.infrastructure.engine.models.surface_dead_letter_entry import SurfaceDeadLetterEntry
from vibey.infrastructure.engine.models.surface_operation_state import SurfaceOperationState
from vibey.infrastructure.engine.repositories.interfaces.postgres_surface_dead_letter_repository_interface import (  # noqa: E501
    PostgresSurfaceDeadLetterRepositoryInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_surface_operation_repository_interface import (  # noqa: E501
    PostgresSurfaceOperationRepositoryInterface,
)
from vibey.infrastructure.engine.services.dead_letter_arguments import DeadLetterArguments
from vibey.infrastructure.engine.services.elapsed_milliseconds import ElapsedMilliseconds
from vibey.infrastructure.engine.services.interfaces.surface_dead_letter_reconciler_interface import (  # noqa: E501
    SurfaceDeadLetterReconcilerInterface,
)
from vibey.infrastructure.engine.services.interfaces.surface_ledger_recorder_interface import (
    SurfaceLedgerRecorderInterface,
)


class SurfaceDeadLetterReconciler(SurfaceDeadLetterReconcilerInterface):
    """One lane's dead queue. The lane's tick drives it."""

    def __init__(
        self,
        *,
        surface: SurfaceName,
        client: AmqpClientInterface,
        names: SurfaceQueueNamesInterface,
        dead_letters: PostgresSurfaceDeadLetterRepositoryInterface,
        operations: PostgresSurfaceOperationRepositoryInterface,
        recorder: SurfaceLedgerRecorderInterface,
        settings: SurfacesConfig,
        clock: ClockInterface,
        logger: LoggerInterface,
        instance: str,
        codec: SurfaceProtocolCodecInterface | None = None,
        redactor: SurfaceRequestRedactorInterface | None = None,
        catalogue: SurfaceCatalogueInterface | None = None,
    ) -> None:
        self._surface = surface
        self._client = client
        self._names = names
        self._dead_letters = dead_letters
        self._operations = operations
        self._recorder = recorder
        self._settings = settings
        self._clock = clock
        self._logger = logger
        self._instance = instance
        self._codec = codec or SurfaceProtocolCodec()
        self._catalogue = catalogue or SurfaceCatalogue()
        self._arguments = DeadLetterArguments(redactor, self._catalogue)

    async def drain(self) -> int:
        queue = self._names.dead_queue(self._surface)
        started = self._clock.now()
        drained = recorded = malformed = 0
        for _ in range(self._settings.dead_drain_batch):
            delivery = await self._client.get(queue)
            if delivery is None:
                break
            try:
                inserted, reason = await self._keep(delivery)
            except Exception as exc:
                # The type only: a store's message can carry its connection string.
                self._logger.error(
                    "surface.dead_letter_drain_failed",
                    surface=self._surface.value,
                    error=type(exc).__name__,
                )
                await delivery.abandon()
                break
            await delivery.complete()
            drained += 1
            recorded += inserted
            malformed += reason is DeadLetterReason.MALFORMED
        if drained:
            self._logger.info(
                "surface.dead_letters_drained",
                surface=self._surface.value,
                drained=drained,
                recorded=recorded,
                duplicates=drained - recorded,
                malformed=malformed,
                elapsed_ms=ElapsedMilliseconds().between(started, self._clock.now()),
            )
        return drained

    async def _keep(self, delivery: AmqpDeliveryInterface) -> tuple[bool, DeadLetterReason]:
        """Write one message down; whether its row is new, and why it was set aside."""
        dead, dedupe_key, caller = self._read(delivery)
        inserted = await self._dead_letters.record(
            SurfaceDeadLetterEntry(
                surface=dead.surface.value,
                operation=dead.operation,
                op_id=dead.op_id,
                request_id=dead.request_id,
                dedupe_key=dedupe_key,
                reason=dead.reason.value,
                detail=dead.detail,
                attempts=dead.attempts,
                delivery_count=dead.delivery_count,
                instance=dead.instance,
                dead_lettered_at=dead.dead_lettered_at,
                request=dead.request,
                retained=dead.retained,
            )
        )
        # A redelivery may follow an attempt that wrote the row and failed before the park,
        # so it parks and ledgers again: a record may repeat, it is never lost (7.c).
        if inserted or delivery.redelivered:
            await self._park(dead)
            if caller is not None:
                await self._recorder.record_parked(dead, caller)
        return inserted, dead.reason

    async def _park(self, dead: SurfaceDeadLetter) -> None:
        """Answer any later request for a guarded operation with `parked`."""
        if not any(
            spec.operation == dead.operation and spec.idempotency is IdempotencyClass.GUARDED
            for spec in self._catalogue.for_surface(dead.surface)
        ):
            return
        surface = dead.surface.value
        while True:
            row = await self._operations.get(surface, dead.op_id)
            # A done row stands: its effect is recorded.
            if row is None or row.state is SurfaceOperationState.DONE:
                return
            if await self._operations.finish(
                surface=surface,
                op_id=dead.op_id,
                state=SurfaceOperationState.PARKED,
                detail=dead.detail,
                expected=row.state,
            ):
                return

    def _read(
        self, delivery: AmqpDeliveryInterface
    ) -> tuple[SurfaceDeadLetter, str, SurfaceCaller | None]:
        """The dead letter, its dedupe key and its caller. Never fails on the body."""
        evidence = delivery.properties.type == "surface.dead"
        try:
            if evidence:
                dead = self._codec.dead_from_bytes(delivery.body)
                key = delivery.properties.message_id or dead.message_id
                return dead, key, self._caller_of(dead)
            request = self._codec.request_from_bytes(delivery.body)
        except MalformedSurfaceMessage:
            return self._unreadable(delivery)
        dead = self._rejected(request, delivery.delivery_count)
        return dead, dead.message_id, request.caller

    def _caller_of(self, dead: SurfaceDeadLetter) -> SurfaceCaller | None:
        try:
            return self._codec.decode_request(dead.request).caller
        except MalformedSurfaceMessage:
            return None

    def _rejected(self, request: SurfaceRequest, delivery_count: int) -> SurfaceDeadLetter:
        """A request the broker dead-lettered: rejected by the lane, or past its limit."""
        reason = (
            DeadLetterReason.DELIVERY_LIMIT
            if request.surface is self._surface
            else DeadLetterReason.WRONG_SURFACE
        )
        args, retained = self._arguments.of(request)
        return SurfaceDeadLetter(
            surface=request.surface,
            operation=request.operation,
            op_id=request.op_id,
            request_id=request.request_id,
            reason=reason,
            detail=f"dead-lettered by the broker: {reason.value}",
            attempts=0,
            delivery_count=delivery_count,
            instance=self._instance,
            dead_lettered_at=self._clock.now(),
            request=self._codec.encode_request(replace(request, args=args)),
            retained=retained,
        )

    def _unreadable(self, delivery: AmqpDeliveryInterface) -> tuple[SurfaceDeadLetter, str, None]:
        """Only the length and digest: an unreadable body may still carry a secret."""
        digest = hashlib.sha256(delivery.body).hexdigest()
        dead = SurfaceDeadLetter(
            surface=self._surface,
            operation="?",
            op_id="?",
            request_id=delivery.properties.message_id or f"sha256:{digest}",
            reason=DeadLetterReason.MALFORMED,
            detail="the message could not be decoded",
            attempts=0,
            delivery_count=delivery.delivery_count,
            instance=self._instance,
            dead_lettered_at=self._clock.now(),
            request={"bytes": len(delivery.body), "sha256": digest},
            retained=False,
        )
        return dead, f"sha256:{digest}:malformed", None
