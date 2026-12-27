# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.infrastructure.engine.services.interfaces.event_appender_interface import (
    EventAppenderInterface,
)


@runtime_checkable
class ConnectionEventAppenderInterface(EventAppenderInterface, Protocol):
    """Appends a draft on a caller-owned connection."""
