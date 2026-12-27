# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The email port, queued."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.email_port_interface import (
    EmailPortInterface,
)


@runtime_checkable
class QueuedEmailInterface(EmailPortInterface, Protocol):
    """The port, carried by the surface's lane."""
