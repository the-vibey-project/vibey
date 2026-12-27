# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The AMQP client every queue, loop and surface lane shares: aio-pika behind the contract.

ADR-0044 §14. `InMemoryAmqpClient` is the network-free double, and words its refusals the
same way.
"""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import Awaitable, Callable, Mapping
from typing import Any

import aio_pika
from aio_pika import exceptions as amqp_exceptions
from aio_pika.abc import (
    AbstractChannel,
    AbstractIncomingMessage,
    AbstractQueue,
    AbstractRobustConnection,
)
from aiormq.exceptions import ChannelLockedResource
from pamqp import commands

from vibey.infrastructure.bootstrap.models.amqp_error import AmqpError
from vibey.infrastructure.bootstrap.models.amqp_exclusive_consumer_refused import (
    AmqpExclusiveConsumerRefused,
)
from vibey.infrastructure.bootstrap.models.amqp_not_connected import AmqpNotConnected
from vibey.infrastructure.bootstrap.models.amqp_properties import AmqpProperties
from vibey.infrastructure.bootstrap.models.amqp_publish_error import AmqpPublishError
from vibey.infrastructure.bootstrap.models.amqp_settings import AmqpSettings
from vibey.infrastructure.bootstrap.services.amqp_delivery import AmqpDelivery
from vibey.infrastructure.bootstrap.services.heartbeat import Heartbeat
from vibey.infrastructure.bootstrap.services.interfaces.amqp_client_interface import (
    AmqpClientInterface,
)
from vibey.infrastructure.bootstrap.services.interfaces.amqp_delivery_interface import (
    AmqpDeliveryInterface,
)


class AmqpClient(AmqpClientInterface):
    """A robust connection, one confirming publish channel, a second without confirms once a
    publish asks for it, and a channel per consumer."""

    def __init__(
        self,
        settings: AmqpSettings,
        *,
        connector: Callable[[str], Awaitable[AbstractRobustConnection]] = aio_pika.connect_robust,
    ) -> None:
        self._settings = settings
        self._connector = connector
        self._link: tuple[AbstractRobustConnection, AbstractChannel] | None = None
        self._opening = asyncio.Lock()
        self._unconfirmed: AbstractChannel | None = None
        self._closed = False
        self._declared: dict[str, AbstractQueue] = {}
        # The declarations a consumer repeats: these queues do not outlive a connection.
        self._transient: dict[str, dict[str, Any]] = {}
        self._consumers: dict[str, AbstractQueue] = {}
        self._exclusive: set[str] = set()  # queues this client holds alone, or is taking
        self._locks: dict[str, tuple[str, AbstractChannel]] = {}  # by consumer tag

    async def connect(self) -> None:
        self._closed = False
        await self._open()

    async def close(self) -> None:
        self._closed = True
        async with self._opening:
            link, self._link = self._link, None
            unconfirmed, self._unconfirmed = self._unconfirmed, None
            self._declared.clear()
            self._transient.clear()
            self._consumers.clear()
            self._exclusive.clear()
            self._locks.clear()
            if unconfirmed is not None:
                await self._drop(unconfirmed)
            if link is not None:
                await link[0].close()

    async def declare_exchange(self, name: str, kind: str) -> None:
        if kind not in ("direct", "topic", "fanout"):
            raise ValueError(f"exchange kind must be direct, topic or fanout, not {kind!r}")
        _, channel = await self._open()
        try:
            await channel.declare_exchange(name, kind, durable=True)
        except amqp_exceptions.ChannelPreconditionFailed as exc:
            raise AmqpError(
                f"PRECONDITION_FAILED - exchange {name!r} was declared with other arguments"
            ) from exc

    async def declare_queue(
        self,
        name: str,
        *,
        arguments: Mapping[str, object] | None = None,
        durable: bool = True,
        exclusive: bool = False,
        auto_delete: bool = False,
    ) -> str:
        _, channel = await self._open()
        # aio-pika types field tables narrowly; the contract takes any value the broker may.
        table: dict[str, Any] | None = dict(arguments) if arguments is not None else None
        try:
            queue = await channel.declare_queue(
                name,
                durable=durable,
                exclusive=exclusive,
                auto_delete=auto_delete,
                arguments=table,
            )
        except amqp_exceptions.ChannelPreconditionFailed as exc:
            raise AmqpError(
                f"PRECONDITION_FAILED - queue {name!r} was declared with other arguments"
            ) from exc
        self._declared[queue.name] = queue
        if exclusive or auto_delete or not durable:
            self._transient[queue.name] = {
                "durable": durable,
                "exclusive": exclusive,
                "auto_delete": auto_delete,
                "arguments": table,
            }
        return queue.name

    async def bind(self, queue: str, exchange: str, routing_key: str) -> None:
        _, channel = await self._open()
        # A binding made through the declared queue is made again after a reconnect.
        target = self._declared.get(queue) or await channel.get_queue(queue, ensure=False)
        await target.bind(exchange, routing_key=routing_key)

    async def delete_queue(self, name: str) -> None:
        _, channel = await self._open()
        await channel.queue_delete(name)
        # Forgotten too, or a reconnect would declare it again.
        self._declared.pop(name, None)
        self._transient.pop(name, None)

    async def delete_exchange(self, name: str) -> None:
        _, channel = await self._open()
        await channel.exchange_delete(name)

    async def publish(
        self,
        exchange: str,
        routing_key: str,
        body: bytes,
        properties: AmqpProperties,
        *,
        mandatory: bool = True,
        confirm: bool = True,
    ) -> None:
        if mandatory and not confirm:
            raise ValueError(
                "an unconfirmed publish cannot be mandatory: a return would arrive after the "
                "call returned"
            )
        _, channel = await self._open()
        if not confirm:
            channel = await self._unconfirmed_channel()
        target = (
            await channel.get_exchange(exchange, ensure=False)
            if exchange
            else channel.default_exchange
        )
        headers: dict[str, Any] = dict(properties.headers)
        message = aio_pika.Message(
            body,
            headers=headers,
            content_type=properties.content_type,
            delivery_mode=properties.delivery_mode,
            priority=properties.priority,
            correlation_id=properties.correlation_id,
            reply_to=properties.reply_to,
            message_id=properties.message_id,
            type=properties.type,
        )
        outcome = "confirmed" if confirm else "sent"
        refused = f"publish to {exchange!r} with routing key {routing_key!r} was not {outcome}"
        try:
            confirmation = await target.publish(
                message,
                routing_key,
                mandatory=mandatory,
                timeout=self._settings.publish_timeout_seconds,
            )
        except (
            amqp_exceptions.AMQPError,
            amqp_exceptions.ChannelInvalidStateError,
            TimeoutError,
        ) as exc:
            raise AmqpPublishError(f"{refused}: {type(exc).__name__}") from exc
        if confirm and not isinstance(confirmation, commands.Basic.Ack):
            raise AmqpPublishError(f"{refused}: no Basic.Ack")

    async def consume(
        self,
        queue: str,
        *,
        prefetch: int,
        handler: Callable[[AmqpDeliveryInterface], Awaitable[None]],
        exclusive: bool = False,
    ) -> str:
        if prefetch < 1:
            raise ValueError("prefetch must be at least 1")
        connection, _ = await self._open()
        if exclusive:
            return await self._consume_alone(connection, queue, prefetch, handler)
        channel = await self._consumer_channel(connection, prefetch)
        try:
            return await self._start(channel, queue, handler)
        except AmqpError:
            await self._drop(channel)
            raise

    async def consumer_count(self, queue: str) -> int | None:
        found = await self._look(queue)
        return None if found is None else found.consumer_count

    async def queue_depth(self, queue: str) -> int | None:
        found = await self._look(queue)
        return None if found is None else found.message_count

    async def cancel(self, tag: str) -> None:
        await self._open()
        source = self._consumers.pop(tag, None)
        held = self._locks.pop(tag, None)
        cancelled = False
        try:
            if source is not None:
                await source.cancel(tag)
            cancelled = True
        finally:
            if held is not None:
                await self._release(*held, stopped=cancelled)

    async def get(self, queue: str) -> AmqpDeliveryInterface | None:
        _, channel = await self._open()
        source = await channel.get_queue(queue, ensure=False)
        message = await source.get(no_ack=False, fail=False)
        return None if message is None else AmqpDelivery(message)

    async def _consume_alone(
        self,
        connection: AbstractRobustConnection,
        queue: str,
        prefetch: int,
        handler: Callable[[AmqpDeliveryInterface], Awaitable[None]],
    ) -> str:
        """Consume ``queue`` while holding its lock queue, which the broker gives to one
        connection at a time. A quorum queue ignores ``basic.consume``'s own exclusive flag."""
        # The broker lets a connection declare its own exclusive queue again, so refuse that
        # here, and before the first await, so two calls cannot both pass.
        if queue in self._exclusive:
            raise AmqpExclusiveConsumerRefused(queue)
        self._exclusive.add(queue)
        try:
            found = await self._look(queue)
            if found is None:
                raise AmqpError(f"NOT_FOUND - no queue {queue!r}")
            if found.consumer_count:
                raise AmqpExclusiveConsumerRefused(queue)
            channel = await self._consumer_channel(connection, prefetch)
            try:
                # First on its channel: a reconnect declares in this order and stops at a
                # refusal, so a consumer that lost the lock is not restored without it.
                await channel.declare_queue(self._lock_name(queue), exclusive=True)
            except ChannelLockedResource as exc:
                await self._drop(channel)
                raise AmqpExclusiveConsumerRefused(queue) from exc
            try:
                tag = await self._start(channel, queue, handler)
            except BaseException:
                await self._abandon_lock(queue, channel)
                raise
        except BaseException:
            self._exclusive.discard(queue)
            raise
        self._locks[tag] = (queue, channel)
        return tag

    async def _release(self, queue: str, channel: AbstractChannel, *, stopped: bool) -> None:
        """Give up ``queue``'s lock. This client never goes on refusing a queue it has let go."""
        try:
            if stopped:
                # Deleted on the channel that declared it, so a reconnect does not declare it again.
                with contextlib.suppress(Exception):
                    await channel.queue_delete(self._lock_name(queue))
                    return
            await self._abandon_lock(queue, channel)
        finally:
            self._exclusive.discard(queue)

    async def _abandon_lock(self, queue: str, channel: AbstractChannel) -> None:
        """Close the lock's channel, which ends its consumer and stops a reconnect restoring
        either, then delete the lock on the publish channel."""
        await self._drop(channel)
        _, publisher = await self._open()
        with contextlib.suppress(Exception):
            await publisher.queue_delete(self._lock_name(queue))

    async def _unconfirmed_channel(self) -> AbstractChannel:
        """The publish channel that awaits no confirm, opened on first use."""
        async with self._opening:
            if self._link is None:  # closed while this publish waited for the lock
                raise AmqpNotConnected("AmqpClient is closed; call connect() first")
            if self._unconfirmed is None:
                self._unconfirmed = await self._link[0].channel(publisher_confirms=False)
            return self._unconfirmed

    async def _consumer_channel(
        self, connection: AbstractRobustConnection, prefetch: int
    ) -> AbstractChannel:
        channel = await connection.channel(publisher_confirms=False)
        await channel.set_qos(prefetch_count=prefetch)
        return channel

    async def _start(
        self,
        channel: AbstractChannel,
        queue: str,
        handler: Callable[[AmqpDeliveryInterface], Awaitable[None]],
    ) -> str:
        try:
            # The robust channel remembers either call and repeats it after a reconnect; a
            # queue object got without one is forgotten, and its consumer with it. A queue that
            # went with the connection is declared again, since looking for it would fail the
            # whole reconnect, over and over. ensure=True is a passive declare.
            declaration = self._transient.get(queue)
            if declaration is None:
                source = await channel.get_queue(queue, ensure=True)
            else:
                source = await channel.declare_queue(queue, **declaration)
        except amqp_exceptions.ChannelNotFoundEntity as exc:
            raise AmqpError(f"NOT_FOUND - no queue {queue!r}") from exc

        async def push(message: AbstractIncomingMessage) -> None:
            Heartbeat.record_consumer_iteration()
            await handler(AmqpDelivery(message))

        tag = await source.consume(push)
        self._consumers[tag] = source
        return tag

    async def _drop(self, channel: AbstractChannel) -> None:
        """Close a channel of this client's; the broker may have closed it already."""
        with contextlib.suppress(Exception):
            await channel.close()

    def _lock_name(self, queue: str) -> str:
        return f"{queue}.lock"

    async def _look(self, queue: str) -> commands.Queue.DeclareOk | None:
        """What the broker says about ``queue`` by a passive declare, which changes nothing."""
        connection, _ = await self._open()
        # Its own channel: the broker closes the one a passive declare fails on.
        channel = await connection.channel(publisher_confirms=False)
        try:
            return (await channel.declare_queue(queue, passive=True)).declaration_result
        except amqp_exceptions.ChannelNotFoundEntity:
            return None
        finally:
            # The broker may have closed it already, and the answer is in hand either way.
            with contextlib.suppress(Exception):
                await channel.close()

    async def _open(self) -> tuple[AbstractRobustConnection, AbstractChannel]:
        """The live connection and publish channel, opened on first use."""
        if self._closed:
            raise AmqpNotConnected("AmqpClient is closed; call connect() first")
        async with self._opening:
            if self._link is None:
                connection = await self._connector(
                    self._settings.to_connection_url(self._settings.connection_name)
                )
                try:
                    channel = await connection.channel(
                        publisher_confirms=True, on_return_raises=True
                    )
                except BaseException:
                    await connection.close()
                    raise
                self._link = (connection, channel)
            return self._link
