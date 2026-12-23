# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""An AMQP broker in memory, behind the client contract.

The family had no AMQP client; the management HTTP API's `get` is a diagnostics endpoint with
at-most-once, prefetch-free semantics (vibey/infrastructure/engine/services/rabbit_mq_bus_adapter.py).
ADR-0044 §14.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Mapping

from vibey.infrastructure.bootstrap.models._amqp_consumer_state import _AmqpConsumerState
from vibey.infrastructure.bootstrap.models._amqp_exchange_state import _AmqpExchangeState
from vibey.infrastructure.bootstrap.models._amqp_queue_state import _AmqpQueueState
from vibey.infrastructure.bootstrap.models._stored_amqp_message import _StoredAmqpMessage
from vibey.infrastructure.bootstrap.models.amqp_error import AmqpError
from vibey.infrastructure.bootstrap.models.amqp_exclusive_consumer_refused import (
    AmqpExclusiveConsumerRefused,
)
from vibey.infrastructure.bootstrap.models.amqp_not_connected import AmqpNotConnected
from vibey.infrastructure.bootstrap.models.amqp_properties import AmqpProperties
from vibey.infrastructure.bootstrap.models.amqp_publish_error import AmqpPublishError
from vibey.infrastructure.bootstrap.services.heartbeat import Heartbeat
from vibey.infrastructure.bootstrap.services.in_memory_amqp_delivery import InMemoryAmqpDelivery
from vibey.infrastructure.bootstrap.services.interfaces.amqp_delivery_interface import (
    AmqpDeliveryInterface,
)
from vibey.infrastructure.bootstrap.services.interfaces.in_memory_amqp_client_interface import (
    InMemoryAmqpClientInterface,
)


class InMemoryAmqpClient(InMemoryAmqpClientInterface):
    """Routing, prefetch, redelivery and dead-lettering with no network."""

    def __init__(self) -> None:
        self.published: list[tuple[str, str, bytes, AmqpProperties]] = []
        self.dropped: list[tuple[str, str, bytes, AmqpProperties]] = []
        self._closed = False
        self._exchanges: dict[str, _AmqpExchangeState] = {}
        self._queues: dict[str, _AmqpQueueState] = {}
        self._consumers: dict[str, _AmqpConsumerState] = {}
        # Insertion order is delivery order, which is the order a closed channel gives back.
        self._unsettled: dict[InMemoryAmqpDelivery, tuple[str, _StoredAmqpMessage, str | None]] = {}
        self._named_queues = 0
        self._tags = 0

    async def connect(self) -> None:
        self._closed = False

    async def close(self) -> None:
        if self._closed:
            return
        self._consumers.clear()
        held = list(self._unsettled.values())
        self._unsettled.clear()
        for queue in self._queues:
            await self._give_back(queue, [m for name, m, _ in held if name == queue])
        self._closed = True

    async def declare_exchange(self, name: str, kind: str) -> None:
        self._check_open()
        if not name:
            raise AmqpError("the default exchange cannot be declared")
        if kind not in ("direct", "topic", "fanout"):
            raise ValueError(f"exchange kind must be direct, topic or fanout, not {kind!r}")
        if self._exchanges.setdefault(name, _AmqpExchangeState(kind)).kind != kind:
            raise AmqpError(
                f"PRECONDITION_FAILED - exchange {name!r} was declared with other arguments"
            )

    async def declare_queue(
        self,
        name: str,
        *,
        arguments: Mapping[str, object] | None = None,
        durable: bool = True,
        exclusive: bool = False,
        auto_delete: bool = False,
    ) -> str:
        self._check_open()
        if not name:
            self._named_queues += 1
            name = f"amq.gen-{self._named_queues}"
        wanted = _AmqpQueueState(dict(arguments or {}), durable, exclusive, auto_delete)
        have = self._queues.setdefault(name, wanted)
        if (have.arguments, have.durable, have.exclusive, have.auto_delete) != (
            wanted.arguments,
            durable,
            exclusive,
            auto_delete,
        ):
            raise AmqpError(
                f"PRECONDITION_FAILED - queue {name!r} was declared with other arguments"
            )
        return name

    async def bind(self, queue: str, exchange: str, routing_key: str) -> None:
        self._check_open()
        self._queue(queue)
        if exchange not in self._exchanges:
            raise AmqpError(f"NOT_FOUND - no exchange {exchange!r}")
        bindings = self._exchanges[exchange].bindings
        if (queue, routing_key) not in bindings:
            bindings.append((queue, routing_key))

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
        self._check_open()
        missing = bool(exchange) and exchange not in self._exchanges
        if missing and confirm:
            raise AmqpPublishError(f"NOT_FOUND - no exchange {exchange!r}")
        queues = [] if missing else self._route(exchange, routing_key)
        if not queues and mandatory:
            raise AmqpPublishError(
                f"NO_ROUTE - {exchange!r} has no queue bound for routing key {routing_key!r}"
            )
        self.published.append((exchange, routing_key, body, properties))
        if not queues and not confirm:
            self.dropped.append((exchange, routing_key, body, properties))
        for queue in queues:
            self._queues[queue].messages.append(_StoredAmqpMessage(body, properties, routing_key))
        for queue in queues:
            await self._push(queue)

    async def consume(
        self,
        queue: str,
        *,
        prefetch: int,
        handler: Callable[[AmqpDeliveryInterface], Awaitable[None]],
        exclusive: bool = False,
    ) -> str:
        self._check_open()
        if prefetch < 1:
            raise ValueError("prefetch must be at least 1")
        self._queue(queue)
        # A plain consumer is accepted beside an exclusive one, as a quorum queue accepts it.
        if exclusive and any(held.queue == queue for held in self._consumers.values()):
            raise AmqpExclusiveConsumerRefused(queue)
        self._tags += 1
        tag = f"ctag-{self._tags}"
        self._consumers[tag] = _AmqpConsumerState(queue, prefetch, handler)
        await self._push(queue)
        return tag

    async def consumer_count(self, queue: str) -> int | None:
        self._check_open()
        if queue not in self._queues:
            return None
        return sum(consumer.queue == queue for consumer in self._consumers.values())

    async def queue_depth(self, queue: str) -> int | None:
        self._check_open()
        # A delivery leaves the queue's list until it is given back, so the list is what is ready.
        return len(self._queues[queue].messages) if queue in self._queues else None

    async def cancel(self, tag: str) -> None:
        self._check_open()
        self._consumers.pop(tag, None)

    async def get(self, queue: str) -> AmqpDeliveryInterface | None:
        self._check_open()
        messages = self._queue(queue).messages
        return self._deliver(queue, messages.popleft(), None) if messages else None

    async def simulate_channel_close(self, tag: str) -> None:
        self._check_open()
        consumer = self._consumers.pop(tag, None)
        if consumer is None:
            raise AmqpError(f"no consumer {tag!r}")
        held = [d for d, (_, _, holder) in self._unsettled.items() if holder == tag]
        returned = [self._unsettled.pop(delivery)[1] for delivery in held]
        await self._give_back(consumer.queue, returned)

    async def expire(self, queue: str) -> None:
        self._check_open()
        state = self._queue(queue)
        if "x-message-ttl" not in state.arguments:
            raise AmqpError(f"queue {queue!r} has no x-message-ttl")
        waiting = list(state.messages)
        state.messages.clear()
        for message in waiting:
            await self._bury(queue, message)

    def _check_open(self) -> None:
        if self._closed:
            raise AmqpNotConnected("InMemoryAmqpClient is closed; call connect() first")

    def _queue(self, name: str) -> _AmqpQueueState:
        if name not in self._queues:
            raise AmqpError(f"NOT_FOUND - no queue {name!r}")
        return self._queues[name]

    def _route(self, exchange: str, routing_key: str) -> list[str]:
        """The queues a message reaches, in binding order, each once."""
        if not exchange:  # the default exchange: the routing key names the queue
            return [routing_key] if routing_key in self._queues else []
        state = self._exchanges[exchange]
        words = routing_key.split(".")
        return list(
            dict.fromkeys(
                queue
                for queue, key in state.bindings
                if state.kind == "fanout"
                or (state.kind == "direct" and key == routing_key)
                or (state.kind == "topic" and self._topic_matches(key.split("."), words))
            )
        )

    def _topic_matches(self, pattern: list[str], words: list[str]) -> bool:
        """``*`` is exactly one word and ``#`` is any number of them."""
        if not pattern:
            return not words
        head, rest = pattern[0], pattern[1:]
        if head == "#":
            return any(self._topic_matches(rest, words[i:]) for i in range(len(words) + 1))
        if not words:
            return False
        return head in ("*", words[0]) and self._topic_matches(rest, words[1:])

    def _deliver(
        self, queue: str, message: _StoredAmqpMessage, tag: str | None
    ) -> InMemoryAmqpDelivery:
        delivery = InMemoryAmqpDelivery(message, self._settle)
        self._unsettled[delivery] = (queue, message, tag)
        return delivery

    def _free_consumer(self, queue: str) -> str | None:
        held = [tag for _, _, tag in self._unsettled.values()]
        return next(
            (
                tag
                for tag, consumer in self._consumers.items()
                if consumer.queue == queue and held.count(tag) < consumer.prefetch
            ),
            None,
        )

    async def _push(self, queue: str) -> None:
        state = self._queues[queue]
        if state.pushing:  # a handler settled inline; the loop below is already running
            return
        state.pushing = True
        try:
            while state.messages and (tag := self._free_consumer(queue)) is not None:
                delivery = self._deliver(queue, state.messages.popleft(), tag)
                Heartbeat.record_consumer_iteration()
                await self._consumers[tag].handler(delivery)
        finally:
            state.pushing = False

    async def _settle(self, delivery: InMemoryAmqpDelivery, outcome: str) -> bool:
        entry = self._unsettled.pop(delivery, None)
        if entry is None:
            return False
        queue, message, _ = entry
        Heartbeat.record_message_settled()
        if outcome == "abandon":
            await self._give_back(queue, [message])
        elif outcome == "dead_letter":
            await self._bury(queue, message)
        await self._push(queue)
        return True

    async def _give_back(self, queue: str, messages: list[_StoredAmqpMessage]) -> None:
        """Return messages to the head in order, burying those past the delivery limit."""
        state = self._queues[queue]
        limit = state.arguments.get("x-delivery-limit")
        kept: list[_StoredAmqpMessage] = []
        spent: list[_StoredAmqpMessage] = []
        for message in messages:
            message.count += 1
            over = isinstance(limit, int) and message.count > limit
            (spent if over else kept).append(message)
        state.messages.extendleft(reversed(kept))
        for message in spent:
            await self._bury(queue, message)
        await self._push(queue)

    async def _bury(self, queue: str, message: _StoredAmqpMessage) -> None:
        """Send a message to its queue's dead-letter exchange as a fresh one, or drop it."""
        exchange = self._queues[queue].arguments.get("x-dead-letter-exchange")
        if not isinstance(exchange, str) or exchange not in self._exchanges:
            return
        targets = self._route(exchange, message.routing_key)
        for target in targets:
            self._queues[target].messages.append(
                _StoredAmqpMessage(message.body, message.properties, message.routing_key)
            )
        for target in targets:
            await self._push(target)
