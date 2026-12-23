# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The caller's end of a surface lane's answers (ADR-0047 §6, step 1).

One server-named, exclusive queue per process, which only that process's connection can
consume; each reply goes to the call waiting for its ``correlation_id``. RabbitMQ's direct
reply-to is held back until there is a measurement for it (§10).
"""

from __future__ import annotations

import asyncio
import contextlib

from vibey.application.engine.services.interfaces.logger_interface import LoggerInterface
from vibey.domain.engine.contracts.malformed_surface_message import MalformedSurfaceMessage
from vibey.domain.engine.models.surface_reply import SurfaceReply
from vibey.domain.engine.services.interfaces.surface_protocol_codec_interface import (
    SurfaceProtocolCodecInterface,
)
from vibey.domain.engine.services.surface_protocol_codec import SurfaceProtocolCodec
from vibey.infrastructure.bootstrap.models.amqp_not_connected import AmqpNotConnected
from vibey.infrastructure.bootstrap.services.interfaces.amqp_client_interface import (
    AmqpClientInterface,
)
from vibey.infrastructure.bootstrap.services.interfaces.amqp_delivery_interface import (
    AmqpDeliveryInterface,
)
from vibey.infrastructure.engine.services.interfaces.surface_reply_router_interface import (
    SurfaceReplyRouterInterface,
)


class SurfaceReplyRouter(SurfaceReplyRouterInterface):
    """Declares the reply queue once and matches replies to waiting futures. Nothing else."""

    def __init__(
        self,
        client: AmqpClientInterface,
        *,
        logger: LoggerInterface,
        codec: SurfaceProtocolCodecInterface | None = None,
        prefetch: int = 256,
    ) -> None:
        self._client = client
        self._logger = logger
        self._codec = codec or SurfaceProtocolCodec()
        self._prefetch = prefetch
        self._starting = asyncio.Lock()
        self._consuming: tuple[str, str] | None = None  # (queue, consumer tag)
        self._waiting: dict[str, asyncio.Future[SurfaceReply]] = {}

    async def reply_to(self) -> str:
        async with self._starting:
            if self._consuming is None:
                queue = await self._client.declare_queue(
                    "", exclusive=True, auto_delete=True, durable=False
                )
                tag = await self._client.consume(
                    queue, prefetch=self._prefetch, handler=self._on_reply
                )
                self._consuming = (queue, tag)
            return self._consuming[0]

    def expect(self, request_id: str) -> asyncio.Future[SurfaceReply]:
        if request_id in self._waiting:
            raise ValueError(f"already waiting for a reply to {request_id!r}")
        future: asyncio.Future[SurfaceReply] = asyncio.get_running_loop().create_future()
        self._waiting[request_id] = future
        return future

    def forget(self, request_id: str) -> None:
        self._waiting.pop(request_id, None)

    async def close(self) -> None:
        async with self._starting:
            consuming, self._consuming = self._consuming, None
            waiting, self._waiting = self._waiting, {}
            for future in waiting.values():
                future.cancel()
            if consuming is not None:
                # A closed client has no consumer left to cancel.
                with contextlib.suppress(AmqpNotConnected):
                    await self._client.cancel(consuming[1])

    async def _on_reply(self, delivery: AmqpDeliveryInterface) -> None:
        try:
            reply = self._codec.reply_from_bytes(delivery.body)
        except MalformedSurfaceMessage:
            # The size only: a reply's body can carry what the surface returned.
            self._logger.warning("surface.reply_malformed", body_bytes=len(delivery.body))
        else:
            self._resolve(delivery.properties.correlation_id, reply)
        await delivery.complete()

    def _resolve(self, correlation_id: str | None, reply: SurfaceReply) -> None:
        future = None if correlation_id is None else self._waiting.pop(correlation_id, None)
        if future is None or future.done():
            self._logger.debug("surface.reply_unexpected", correlation_id=correlation_id)
            return
        future.set_result(reply)
