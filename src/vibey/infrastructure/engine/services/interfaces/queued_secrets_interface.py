# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The secrets port, queued."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.secrets_port_interface import (
    SecretsPortInterface,
)


@runtime_checkable
class QueuedSecretsInterface(SecretsPortInterface, Protocol):
    """The port, carried by the surface's lane."""
