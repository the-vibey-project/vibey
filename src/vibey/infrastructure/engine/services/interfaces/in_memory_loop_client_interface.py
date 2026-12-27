# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The in-memory loop client. Interfaces declare; they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.infrastructure.engine.services.interfaces.loop_client_interface import (
    LoopClientInterface,
)


@runtime_checkable
class InMemoryLoopClientInterface(LoopClientInterface, Protocol):
    """The in-memory implementation of the loop client."""
