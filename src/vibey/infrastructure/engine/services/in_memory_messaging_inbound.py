# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""In-memory inbound messaging for tests and unconfigured local runs (#1513)."""

from __future__ import annotations

from vibey.infrastructure.engine.models.inbound_batch import InboundBatch
from vibey.infrastructure.engine.models.inbound_message import InboundMessage
from vibey.infrastructure.engine.services.interfaces.in_memory_messaging_inbound_interface import (
    InMemoryMessagingInboundInterface,
)


class InMemoryMessagingInbound(InMemoryMessagingInboundInterface):
    """The watermark is the count of messages already handed out."""

    def __init__(self) -> None:
        self._messages: list[InboundMessage] = []

    def enqueue(self, message: InboundMessage) -> None:
        self._messages.append(message)

    async def receive(self, since: str | None) -> InboundBatch:
        end = str(len(self._messages))
        if since is None:
            return InboundBatch((), end)
        return InboundBatch(tuple(self._messages[int(since) :]), end)
