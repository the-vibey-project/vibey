# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""In-memory SIEM implementation of the SIEM port (ADR-0042)."""

from __future__ import annotations

from vibey.application.engine.services.interfaces.siem_port_interface import SiemPortInterface
from vibey.infrastructure.engine.services.interfaces.in_memory_siem_interface import (
    InMemorySiemInterface,
)


class InMemorySiem(InMemorySiemInterface, SiemPortInterface):
    """Faked event sink for testing and unconfigured local runs."""

    def __init__(self) -> None:
        self.events: list[tuple[str, dict[str, object]]] = []
        self.documents: dict[tuple[str, str], dict[str, object]] = {}

    async def send_event(
        self, index: str, event: dict[str, object], *, idempotency_key: str | None = None
    ) -> None:
        if idempotency_key is not None:
            repeat = (index, idempotency_key) in self.documents
            self.documents[(index, idempotency_key)] = dict(event)
            if repeat:
                return
        self.events.append((index, dict(event)))
