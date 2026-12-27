# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The Matrix receiving adapter; interfaces declare, never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.infrastructure.engine.services.interfaces.messaging_inbound_port_interface import (
    MessagingInboundPortInterface,
)


@runtime_checkable
class MatrixMessagingInboundAdapterInterface(MessagingInboundPortInterface, Protocol):
    """One `/sync` per `receive`."""
