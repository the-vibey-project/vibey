# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The messaging surface's answering seam; interfaces declare, never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.models.inbound_message import InboundMessage


@runtime_checkable
class MessagingResponderInterface(Protocol):
    async def respond(self, inbound: InboundMessage, *, interactions: int, reply: str) -> bool:
        """Send `reply` to `inbound`'s channel if the interaction policy allows; say whether."""
        ...
