# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The receiving half of a chat surface; interfaces declare, never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.models.inbound_batch import InboundBatch


@runtime_checkable
class MessagingInboundPortInterface(Protocol):
    async def receive(self, since: str | None) -> InboundBatch:
        """Every message after the watermark `since`, and the watermark that follows them.

        With no watermark there is nothing to answer: the batch is empty and only says where
        to start, so history is never replied to.
        """
        ...
