# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""In-memory Messaging implementation of the Instant Messenger port (ADR-0042)."""

from __future__ import annotations

from vibey.application.engine.services.interfaces.messaging_port_interface import (
    MessagingPortInterface,
)
from vibey.infrastructure.engine.services.interfaces.in_memory_messaging_interface import (
    InMemoryMessagingInterface,
)


class InMemoryMessaging(InMemoryMessagingInterface, MessagingPortInterface):
    """Faked outbox for testing and unconfigured local runs."""

    def __init__(self) -> None:
        self.sent: list[dict[str, str]] = []
        self._seen_keys: set[str] = set()

    async def send_message(
        self, channel_id: str, message: str, *, idempotency_key: str | None = None
    ) -> None:
        if idempotency_key is not None:
            if idempotency_key in self._seen_keys:
                return
            self._seen_keys.add(idempotency_key)
        self.sent.append({"channel_id": channel_id, "message": message})
