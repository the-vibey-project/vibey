# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""In-memory Email implementation of the Email port (ADR-0042)."""

from __future__ import annotations

from vibey.application.engine.services.interfaces.email_port_interface import EmailPortInterface
from vibey.infrastructure.engine.services.interfaces.in_memory_email_interface import (
    InMemoryEmailInterface,
)


class InMemoryEmail(InMemoryEmailInterface, EmailPortInterface):
    """Faked outbox for testing and unconfigured local runs."""

    def __init__(self) -> None:
        self.sent: list[dict[str, str]] = []
        self.sent_keys: list[str | None] = []
        """The idempotency key of each send, at the same index as `sent`. Nothing deduplicates."""

    async def send_email(
        self, to_addr: str, subject: str, body: str, *, idempotency_key: str | None = None
    ) -> None:
        self.sent_keys.append(idempotency_key)
        self.sent.append({"to": to_addr, "subject": subject, "body": body})
