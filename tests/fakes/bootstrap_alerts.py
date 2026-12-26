# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""In-memory stand-ins for what alerts and message locks talk to."""

from __future__ import annotations

from typing import Any


class RecordingAlertSender:
    """An alert sender that keeps what it was asked to send."""

    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.sent: list[tuple[list[str], str, str]] = []

    def __call__(self, recipients: list[str], subject: str, body: str) -> None:
        if self.error is not None:
            raise self.error
        self.sent.append((list(recipients), subject, body))


class InMemoryLockRenewer:
    """An `AutoLockRenewer`; calling the instance is its factory."""

    def __init__(
        self,
        *,
        construction_error: Exception | None = None,
        close_error: Exception | None = None,
    ) -> None:
        self.construction_error = construction_error
        self.close_error = close_error
        self.registered: list[tuple[Any, Any, float]] = []
        self.closed = 0

    def __call__(self) -> InMemoryLockRenewer:
        if self.construction_error is not None:
            raise self.construction_error
        return self

    def register(self, receiver: Any, msg: Any, *, max_lock_renewal_duration: float) -> None:
        self.registered.append((receiver, msg, max_lock_renewal_duration))

    def close(self) -> None:
        self.closed += 1
        if self.close_error is not None:
            raise self.close_error
