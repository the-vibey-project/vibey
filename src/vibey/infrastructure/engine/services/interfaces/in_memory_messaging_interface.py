# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The in-memory messaging seam.

Mirrors `vibey/infrastructure/messaging/in_memory.py` (ADR-0016). Interfaces
declare; they never consume.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.messaging_port_interface import (
    MessagingPortInterface,
)


@runtime_checkable
class InMemoryMessagingInterface(MessagingPortInterface, Protocol):
    """The in-memory implementation of the Messaging port."""
