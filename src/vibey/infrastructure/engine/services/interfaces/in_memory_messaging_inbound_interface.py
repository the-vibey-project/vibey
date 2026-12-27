# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The in-memory inbound messaging fake; interfaces declare, never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

from vibey.infrastructure.engine.services.interfaces.messaging_inbound_port_interface import (
    MessagingInboundPortInterface,
)

if TYPE_CHECKING:
    from vibey.infrastructure.engine.models.inbound_message import InboundMessage


@runtime_checkable
class InMemoryMessagingInboundInterface(MessagingInboundPortInterface, Protocol):
    def enqueue(self, message: InboundMessage) -> None:
        """Add a message that the next look from before it will find."""
        ...
