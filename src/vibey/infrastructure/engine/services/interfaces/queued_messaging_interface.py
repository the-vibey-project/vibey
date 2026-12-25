# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The messaging port, queued."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.messaging_port_interface import (
    MessagingPortInterface,
)


@runtime_checkable
class QueuedMessagingInterface(MessagingPortInterface, Protocol):
    """The port, carried by the surface's lane."""
