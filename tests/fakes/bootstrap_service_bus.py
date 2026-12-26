# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""In-memory stand-ins for the Service Bus objects the bootstrap context is handed."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any


@dataclass(eq=False)
class FakeMessage:
    """A received message with a body and nothing else."""

    body: Any


class UnreadableBodyMessage:
    """A message whose body can no longer be read."""

    def body(self) -> bytes:
        raise RuntimeError("AMQP frame is gone")


@dataclass
class RecordingReceiver:
    """Records how each message was settled, in order; `failure` is raised on every settle."""

    failure: BaseException | None = None
    completed: list[Any] = field(default_factory=list)
    abandoned: list[Any] = field(default_factory=list)
    dead_lettered: list[dict[str, Any]] = field(default_factory=list)
    journal: list[str] = field(default_factory=list)

    def complete_message(self, message: Any) -> None:
        self._settle("complete")
        self.completed.append(message)

    def abandon_message(self, message: Any) -> None:
        self._settle("abandon")
        self.abandoned.append(message)

    def dead_letter_message(self, message: Any, *, reason: str, error_description: str) -> None:
        self._settle("dead_letter")
        self.dead_lettered.append(
            {"message": message, "reason": reason, "error_description": error_description}
        )

    def _settle(self, action: str) -> None:
        self.journal.append(action)
        if self.failure is not None:
            raise self.failure


@dataclass
class RecordingProcessor:
    """Records what it processed; raises `failure`, or runs `on_process`, when given one."""

    failure: BaseException | None = None
    notify_error: Exception | None = None
    on_process: Callable[[Any], None] | None = None
    journal: list[str] = field(default_factory=list)
    processed: list[Any] = field(default_factory=list)
    notified: list[tuple[Any, BaseException]] = field(default_factory=list)

    def process(self, payload: Any) -> None:
        self.processed.append(payload)
        if self.on_process is not None:
            self.on_process(payload)
        if self.failure is not None:
            raise self.failure

    def notify_failure(self, payload: Any, exc: BaseException) -> None:
        self.journal.append("notify")
        self.notified.append((payload, exc))
        if self.notify_error is not None:
            raise self.notify_error


@dataclass
class RecordingLockRenewer:
    """Records registrations and closes; either can be made to fail."""

    register_error: Exception | None = None
    close_error: Exception | None = None
    registered: list[dict[str, Any]] = field(default_factory=list)
    closed: int = 0

    def register_message(
        self, receiver: Any, message: Any, *, max_lock_renewal_duration: int
    ) -> None:
        if self.register_error is not None:
            raise self.register_error
        self.registered.append(
            {"message": message, "max_lock_renewal_duration": max_lock_renewal_duration}
        )

    def close(self) -> None:
        self.closed += 1
        if self.close_error is not None:
            raise self.close_error


@dataclass
class ScriptedDeadLetters:
    """A dead-letter queue whose contents the test sets."""

    messages: list[dict[str, Any]] = field(default_factory=list)

    def peek_dead_letter_messages(self, *args: Any, **kwargs: Any) -> list[dict[str, Any]]:
        return list(self.messages)


@dataclass
class RecordingEmails:
    """Keeps every email it is asked to send."""

    sent: list[tuple[list[str], str, str]] = field(default_factory=list)

    def send_email(self, recipients: list[str], subject: str, body: str) -> None:
        self.sent.append((list(recipients), subject, body))


def broken_alerting(*args: Any, **kwargs: Any) -> None:
    """An alert seam that always fails."""
    raise RuntimeError("alerting is down")


class MessageLockLostError(Exception):
    """A settlement of a message whose lock is gone."""


@dataclass(eq=False)
class BusMessage:
    body: Any
    delivery_count: int = 0
    locked_until: float | None = None


@dataclass(frozen=True)
class DeadLetter:
    body: Any
    reason: str
    error_description: str


@dataclass
class BusQueue:
    waiting: list[BusMessage] = field(default_factory=list)
    locked: list[BusMessage] = field(default_factory=list)
    dead: list[DeadLetter] = field(default_factory=list)


class InMemoryServiceBus:
    """Queues with peek-lock delivery. A lock lasts `lock_seconds` by the injected clock."""

    def __init__(
        self,
        *,
        clock: Callable[[], float],
        lock_seconds: float = 30.0,
        max_delivery_count: int = 10,
    ) -> None:
        self.clock = clock
        self.lock_seconds = lock_seconds
        self.max_delivery_count = max_delivery_count
        self.queues: dict[str, BusQueue] = {}

    def queue(self, name: str) -> BusQueue:
        return self.queues.setdefault(name, BusQueue())

    def get_queue_sender(self, *, queue_name: str) -> InMemoryBusSender:
        return InMemoryBusSender(self, queue_name)

    def get_queue_receiver(self, *, queue_name: str) -> InMemoryBusReceiver:
        return InMemoryBusReceiver(self, queue_name)

    def dead_letters(self, queue_name: str) -> list[DeadLetter]:
        self.release_expired(queue_name)
        return list(self.queue(queue_name).dead)

    def release_expired(self, queue_name: str) -> None:
        for message in list(self.queue(queue_name).locked):
            if message.locked_until is not None and self.clock() >= message.locked_until:
                self.release(queue_name, message)

    def release(self, queue_name: str, message: BusMessage) -> None:
        """Return a locked message to its queue, or dead-letter it once it is used up."""
        queue = self.queue(queue_name)
        queue.locked.remove(message)
        message.locked_until = None
        if message.delivery_count >= self.max_delivery_count:
            queue.dead.append(DeadLetter(message.body, "MaxDeliveryCountExceeded", ""))
        else:
            queue.waiting.append(message)


class InMemoryBusSender:
    def __init__(self, bus: InMemoryServiceBus, queue_name: str) -> None:
        self._bus = bus
        self._queue_name = queue_name

    def send_messages(self, body: Any) -> None:
        self._bus.queue(self._queue_name).waiting.append(BusMessage(body))


class InMemoryBusReceiver:
    def __init__(self, bus: InMemoryServiceBus, queue_name: str) -> None:
        self._bus = bus
        self._queue_name = queue_name

    def receive_messages(self, *, max_message_count: int = 1) -> list[BusMessage]:
        self._bus.release_expired(self._queue_name)
        queue = self._bus.queue(self._queue_name)
        taken = queue.waiting[:max_message_count]
        del queue.waiting[: len(taken)]
        for message in taken:
            message.delivery_count += 1
            message.locked_until = self._bus.clock() + self._bus.lock_seconds
            queue.locked.append(message)
        return taken

    def complete_message(self, message: BusMessage) -> None:
        self._take(message)

    def abandon_message(self, message: BusMessage) -> None:
        self._check(message)
        self._bus.release(self._queue_name, message)

    def dead_letter_message(
        self, message: BusMessage, *, reason: str, error_description: str
    ) -> None:
        self._take(message)
        self._bus.queue(self._queue_name).dead.append(
            DeadLetter(message.body, reason, error_description)
        )

    def _check(self, message: BusMessage) -> None:
        self._bus.release_expired(self._queue_name)
        if message not in self._bus.queue(self._queue_name).locked:
            raise MessageLockLostError(message.body)

    def _take(self, message: BusMessage) -> None:
        self._check(message)
        self._bus.queue(self._queue_name).locked.remove(message)
        message.locked_until = None
