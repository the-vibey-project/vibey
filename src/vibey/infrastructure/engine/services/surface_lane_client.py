# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The caller's side of a surface lane (ADR-0047 §6-§7).

One operation becomes one message. The wait for its reply is bounded, and nothing here ever
calls the backend directly: that would be a second path to the surface, which sub-doctrine 8.f
forbids.
"""

from __future__ import annotations

import asyncio
import re
from collections.abc import Callable, Mapping
from datetime import timedelta
from typing import Final, cast
from uuid import UUID, uuid4

from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.domain.engine.contracts.surface_request import SurfaceRequest
from vibey.domain.engine.models.not_found import NotFound
from vibey.domain.engine.models.operation_spec import OperationSpec
from vibey.domain.engine.models.reply_status import ReplyStatus
from vibey.domain.engine.models.surface_lane_unavailable import SurfaceLaneUnavailable
from vibey.domain.engine.models.surface_name import SurfaceName
from vibey.domain.engine.models.surface_operation_parked import SurfaceOperationParked
from vibey.domain.engine.models.surface_payload_too_large import SurfacePayloadTooLarge
from vibey.domain.engine.models.surface_reply import SurfaceReply
from vibey.domain.engine.models.surfaces_config import SurfacesConfig
from vibey.domain.engine.services.interfaces.surface_args_codec_interface import (
    SurfaceArgsCodecInterface,
)
from vibey.domain.engine.services.interfaces.surface_catalogue_interface import (
    SurfaceCatalogueInterface,
)
from vibey.domain.engine.services.interfaces.surface_protocol_codec_interface import (
    SurfaceProtocolCodecInterface,
)
from vibey.domain.engine.services.interfaces.surface_queue_names_interface import (
    SurfaceQueueNamesInterface,
)
from vibey.domain.engine.services.surface_args_codec import SurfaceArgsCodec
from vibey.domain.engine.services.surface_catalogue import SurfaceCatalogue
from vibey.domain.engine.services.surface_protocol import SurfaceProtocol
from vibey.domain.engine.services.surface_protocol_codec import SurfaceProtocolCodec
from vibey.infrastructure.bootstrap.models.amqp_error import AmqpError
from vibey.infrastructure.bootstrap.models.amqp_properties import AmqpProperties
from vibey.infrastructure.bootstrap.services.interfaces.amqp_client_interface import (
    AmqpClientInterface,
)
from vibey.infrastructure.engine.services.interfaces.surface_caller_scope_interface import (
    SurfaceCallerScopeInterface,
)
from vibey.infrastructure.engine.services.interfaces.surface_lane_client_interface import (
    SurfaceLaneClientInterface,
)
from vibey.infrastructure.engine.services.interfaces.surface_lane_topology_interface import (
    SurfaceLaneTopologyInterface,
)
from vibey.infrastructure.engine.services.interfaces.surface_reply_router_interface import (
    SurfaceReplyRouterInterface,
)


class SurfaceLaneClient(SurfaceLaneClientInterface):
    """Publishes a request and maps its reply to what the port's caller expects."""

    _KEY: Final = re.compile(SurfaceProtocol.ID_PATTERN)

    def __init__(
        self,
        *,
        client: AmqpClientInterface,
        topology: SurfaceLaneTopologyInterface,
        router: SurfaceReplyRouterInterface,
        names: SurfaceQueueNamesInterface,
        settings: SurfacesConfig,
        clock: ClockInterface,
        caller: SurfaceCallerScopeInterface,
        catalogue: SurfaceCatalogueInterface | None = None,
        args: SurfaceArgsCodecInterface | None = None,
        codec: SurfaceProtocolCodecInterface | None = None,
        new_id: Callable[[], UUID] = uuid4,
    ) -> None:
        self._client = client
        self._topology = topology
        self._router = router
        self._names = names
        self._settings = settings
        self._clock = clock
        self._caller = caller
        self._catalogue = catalogue or SurfaceCatalogue()
        self._args = args or SurfaceArgsCodec()
        self._codec = codec or SurfaceProtocolCodec()
        self._new_id = new_id

    async def call(
        self,
        surface: SurfaceName,
        operation: str,
        arguments: Mapping[str, object],
        *,
        idempotency_key: str | None = None,
    ) -> object:
        spec = self._catalogue.get(surface, operation)
        wire = self._args.to_wire(spec, arguments)
        request = self._request(spec, wire, idempotency_key)
        body = self._codec.request_to_bytes(request)
        limit = self._settings.inline_max_bytes
        if len(body) > limit:
            raise SurfacePayloadTooLarge(surface.value, operation, len(body), limit)
        try:
            await self._topology.declare(surface)
        except (AmqpError, OSError) as exc:
            raise SurfaceLaneUnavailable(surface.value, f"the bus is unreachable: {exc}") from exc
        if spec.is_send and not self._settings.sends_await_outcome:
            await self._publish(spec, request.request_id, body, reply_to=None)
            return None
        return await self._answered(spec, request, body)

    async def ping(self, surface: SurfaceName) -> Mapping[str, object]:
        answer = await self.call(surface, SurfaceCatalogue.PING_OPERATION, {})
        return cast("Mapping[str, object]", answer)

    async def close(self) -> None:
        await self._router.close()

    def _request(
        self, spec: OperationSpec, wire: Mapping[str, object], idempotency_key: str | None
    ) -> SurfaceRequest:
        request_id = str(self._new_id())
        op_id = str(self._new_id()) if idempotency_key is None else idempotency_key
        if self._KEY.fullmatch(op_id) is None:
            raise ValueError(f"idempotency_key must match {SurfaceProtocol.ID_PATTERN}")
        if spec.is_read:
            window = self._settings.read_timeout_seconds
        elif spec.is_send:
            window = self._settings.send_start_by_seconds
        else:
            window = self._settings.write_timeout_seconds
        now = self._clock.now()
        return SurfaceRequest(
            request_id,
            op_id,
            spec.surface,
            spec.operation,
            wire,
            now,
            now + timedelta(seconds=window),
            self._caller.current(),
        )

    async def _publish(
        self, spec: OperationSpec, request_id: str, body: bytes, *, reply_to: str | None
    ) -> None:
        """A read is transient and unconfirmed; everything else is kept and confirmed."""
        key = self._names.read_key if spec.is_read else self._names.write_key
        properties = AmqpProperties(
            message_id=request_id,
            correlation_id=request_id,
            type="surface.request",
            reply_to=reply_to,
            delivery_mode=1 if spec.is_read else 2,
        )
        try:
            await self._client.publish(
                self._names.request_exchange(),
                key(spec.surface),
                body,
                properties,
                mandatory=not spec.is_read,
                confirm=not spec.is_read,
            )
        except (AmqpError, OSError) as exc:
            raise self._refused(spec, exc) from exc

    def _refused(self, spec: OperationSpec, exc: Exception) -> SurfaceLaneUnavailable:
        return SurfaceLaneUnavailable(spec.surface.value, f"the broker refused the request: {exc}")

    async def _answered(self, spec: OperationSpec, request: SurfaceRequest, body: bytes) -> object:
        try:
            reply_to = await self._router.reply_to()
        except (AmqpError, OSError) as exc:
            raise self._refused(spec, exc) from exc
        future = self._router.expect(request.request_id)
        try:
            await self._publish(spec, request.request_id, body, reply_to=reply_to)
            bound = self._settings.operation_timeout_seconds + 1
            timeout = (request.start_by - self._clock.now()).total_seconds() + bound
            try:
                reply = await asyncio.wait_for(future, timeout)
            except TimeoutError as exc:
                raise SurfaceLaneUnavailable(
                    spec.surface.value,
                    f"no reply within {timeout:.0f}s; no lane started "
                    f"{spec.surface.value}.{spec.operation} before its start_by, so it was "
                    "not applied",
                ) from exc
        finally:
            self._router.forget(request.request_id)
        return self._result(spec, request.op_id, reply)

    def _result(self, spec: OperationSpec, op_id: str, reply: SurfaceReply) -> object:
        surface = spec.surface.value
        match reply.status:
            case ReplyStatus.OK:
                return self._args.result_from_wire(spec, reply.result)
            case ReplyStatus.NOT_FOUND:
                missing: type[Exception] = {
                    NotFound.KEY_ERROR: KeyError,
                    NotFound.FILE_NOT_FOUND: FileNotFoundError,
                    NotFound.NONE: RuntimeError,
                }[spec.not_found]
                raise missing(reply.detail)
            case ReplyStatus.ERROR:
                raise RuntimeError(f"{surface}.{spec.operation} failed in its lane: {reply.detail}")
            case ReplyStatus.REJECTED:
                raise ValueError(reply.detail)
            case ReplyStatus.EXPIRED:
                raise SurfaceLaneUnavailable(
                    surface, f"the lane refused it after its start_by: {reply.detail}"
                )
            case _:  # PARKED, the only status left
                raise SurfaceOperationParked(surface, spec.operation, op_id)
