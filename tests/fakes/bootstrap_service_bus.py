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
