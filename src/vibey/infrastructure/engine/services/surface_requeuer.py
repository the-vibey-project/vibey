# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The grant (draft ADR-0047 section 9; ADR-0024's pattern).

A person decides later; nothing waits for them. The request is published before the row
is marked, which is safe because a guarded operation answers a second grant from its
record and a native one is de-duplicated by its backend.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from datetime import datetime, timedelta
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from vibey.domain.engine.contracts.malformed_surface_message import MalformedSurfaceMessage
from vibey.domain.engine.models.dead_letter_reason import DeadLetterReason
from vibey.domain.engine.models.requeue_refused import RequeueRefused
from vibey.domain.engine.services.surface_catalogue import SurfaceCatalogue
from vibey.domain.engine.services.surface_protocol_codec import SurfaceProtocolCodec
from vibey.infrastructure.bootstrap.models.amqp_properties import AmqpProperties
from vibey.infrastructure.engine.models.requeue_result import RequeueResult
from vibey.infrastructure.engine.services.interfaces.surface_requeuer_interface import (
    SurfaceRequeuerInterface,
)

if TYPE_CHECKING:
    from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
    from vibey.domain.engine.contracts.surface_request import SurfaceRequest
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
    from vibey.infrastructure.bootstrap.services.interfaces.amqp_client_interface import (
        AmqpClientInterface,
    )
    from vibey.infrastructure.engine.models.surface_dead_letter_record import (
        SurfaceDeadLetterRecord,
    )
    from vibey.infrastructure.engine.repositories.interfaces.postgres_surface_dead_letter_repository_interface import (  # noqa: E501
        PostgresSurfaceDeadLetterRepositoryInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.surface_lane_topology_interface import (
        SurfaceLaneTopologyInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.surface_ledger_recorder_interface import (
        SurfaceLedgerRecorderInterface,
    )


class SurfaceRequeuer(SurfaceRequeuerInterface):
    def __init__(
        self,
        *,
        dead_letters: PostgresSurfaceDeadLetterRepositoryInterface,
        client: AmqpClientInterface,
        topology: SurfaceLaneTopologyInterface,
        names: SurfaceQueueNamesInterface,
        settings: SurfacesConfig,
        recorder: SurfaceLedgerRecorderInterface,
        clock: ClockInterface,
        codec: SurfaceProtocolCodecInterface | None = None,
        catalogue: SurfaceCatalogueInterface | None = None,
        new_id: Callable[[], UUID] = uuid4,
    ) -> None:
        self._dead_letters = dead_letters
        self._client = client
        self._topology = topology
        self._names = names
        self._settings = settings
        self._recorder = recorder
        self._clock = clock
        self._codec = codec or SurfaceProtocolCodec()
        self._catalogue = catalogue or SurfaceCatalogue()
        self._new_id = new_id

    async def requeue(self, dead_letter_id: UUID, *, answered_by: str) -> RequeueResult:
        if not answered_by.strip():
            raise ValueError("answered_by must name who granted it")
        row = await self._dead_letters.get(dead_letter_id)
        if row is None:
            raise RequeueRefused(f"no dead letter {dead_letter_id}")
        original = self._original(row)
        now = self._clock.now()
        grant = self._grant(original, now)
        await self._publish(grant)
        marked = await self._dead_letters.mark_answered(
            dead_letter_id, answered_by=answered_by, requeue_request_id=grant.request_id, at=now
        )
        if not marked:
            raise RequeueRefused(
                "another person answered it first; the grant was published and is answered "
                "from the operation's record"
            )
        await self._recorder.record_requeued(
            surface=row.surface,
            operation=row.operation,
            op_id=row.op_id,
            dead_letter_id=dead_letter_id,
            new_request_id=grant.request_id,
            answered_by=answered_by,
            caller=grant.caller,
        )
        return RequeueResult(
            dead_letter_id, row.surface, row.operation, row.op_id, grant.request_id
        )

    def _original(self, row: SurfaceDeadLetterRecord) -> SurfaceRequest:
        """The parked request, or a refusal that says why it cannot be granted."""
        if row.answered_at is not None:
            raise RequeueRefused(
                f"dead letter {row.id} was already answered at "
                f"{row.answered_at.isoformat()} by {row.answered_by}"
            )
        if not row.retained:
            raise RequeueRefused(
                f"dead letter {row.id} did not keep its request (it carried a secret or bytes); "
                f"only the caller that made {row.surface}.{row.operation} (op {row.op_id}) "
                "holds the value — repeat the call there"
            )
        invalid = "the stored request is not a valid surface request"
        if row.reason in (DeadLetterReason.MALFORMED, DeadLetterReason.WRONG_SURFACE):
            raise RequeueRefused(invalid)
        try:
            return self._codec.decode_request(row.request)
        except MalformedSurfaceMessage as exc:
            raise RequeueRefused(invalid) from exc

    def _grant(self, original: SurfaceRequest, now: datetime) -> SurfaceRequest:
        send = self._catalogue.get(original.surface, original.operation).is_send
        window = (
            self._settings.send_start_by_seconds if send else self._settings.write_timeout_seconds
        )
        return replace(
            original,
            request_id=str(self._new_id()),
            requested_at=now,
            start_by=now + timedelta(seconds=window),
            grant=True,
        )

    async def _publish(self, grant: SurfaceRequest) -> None:
        try:
            await self._topology.declare(grant.surface)
            await self._client.publish(
                self._names.request_exchange(),
                self._names.write_key(grant.surface),
                self._codec.request_to_bytes(grant),
                # No reply_to: nobody waits. The outcome shows in the ledger and dead letters.
                AmqpProperties(
                    message_id=grant.request_id,
                    correlation_id=grant.request_id,
                    type="surface.request",
                    delivery_mode=2,
                ),
                mandatory=True,
                confirm=True,
            )
        except Exception as exc:
            raise RequeueRefused(f"the bus refused the grant: {exc}; nothing was marked") from exc
