# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""ADR-0046 §3's control exchange: each router process binds its own private queue.

A control command names no seat, so every local host is offered it; each answers only for what
it holds. Bound on the loop's own key and on `all`, a command reaches every process that may
need to act on it.
"""

from __future__ import annotations

from collections.abc import Mapping

import structlog

from vibey.application.engine.services.interfaces.logger_interface import LoggerInterface
from vibey.domain.engine.contracts.malformed_run_message import MalformedRunMessage
from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.models.run_control import RunControl
from vibey.domain.engine.services.interfaces.run_protocol_codec_interface import (
    RunProtocolCodecInterface,
)
from vibey.domain.engine.services.interfaces.run_queue_names_interface import (
    RunQueueNamesInterface,
)
from vibey.infrastructure.bootstrap.services.interfaces.amqp_client_interface import (
    AmqpClientInterface,
)
from vibey.infrastructure.bootstrap.services.interfaces.amqp_delivery_interface import (
    AmqpDeliveryInterface,
)
from vibey.infrastructure.engine.services.interfaces.control_consumer_interface import (
    ControlConsumerInterface,
)
from vibey.infrastructure.engine.services.interfaces.seat_host_interface import SeatHostInterface


class ControlConsumer(ControlConsumerInterface):
    """Hands each control command to the seat host that holds the run."""

    def __init__(
        self,
        *,
        loop_id: Loop,
        amqp: AmqpClientInterface,
        names: RunQueueNamesInterface,
        codec: RunProtocolCodecInterface,
        hosts: Mapping[str, SeatHostInterface],
        prefetch: int = 16,
        logger: LoggerInterface | None = None,
    ) -> None:
        self._loop_id = loop_id
        self._amqp = amqp
        self._names = names
        self._codec = codec
        self._hosts = hosts
        self._prefetch = prefetch
        self._log: LoggerInterface = (
            logger if logger is not None else structlog.get_logger(__name__)
        )
        self._tag: str | None = None

    async def start(self) -> None:
        exchange = self._names.control_exchange()
        await self._amqp.declare_exchange(exchange, "topic")
        queue = await self._amqp.declare_queue("", exclusive=True, auto_delete=True)
        for key in self._names.control_keys(self._loop_id):
            await self._amqp.bind(queue, exchange, key)
        self._tag = await self._amqp.consume(queue, prefetch=self._prefetch, handler=self._handle)

    async def stop(self) -> None:
        tag, self._tag = self._tag, None
        if tag is not None:
            await self._amqp.cancel(tag)

    async def _handle(self, delivery: AmqpDeliveryInterface) -> None:
        try:
            message = self._codec.from_bytes(delivery.body)
        except MalformedRunMessage as exc:
            self._log.warning("control_message_malformed", loop=self._loop_id.value, error=str(exc))
            await delivery.complete()
            return
        if isinstance(message, RunControl):
            self._dispatch(message)
        await delivery.complete()

    def _dispatch(self, message: RunControl) -> None:
        # RunControl guarantees exactly one of `supersedes` (SUPERSEDE) or `run_id`.
        if message.supersedes is not None:
            for host in self._hosts.values():
                host.stop_lower_attempts(message.supersedes.key, message.supersedes.attempt)
        elif message.run_id is not None:  # pragma: no branch
            for host in self._hosts.values():
                if host.control(message.run_id, message.command, message.text):
                    break
