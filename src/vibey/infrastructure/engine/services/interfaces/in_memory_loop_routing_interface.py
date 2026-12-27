# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The in-memory loop routing seam. Interfaces declare; they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.loop_routing_port_interface import (
    LoopRoutingPortInterface,
)


@runtime_checkable
class InMemoryLoopRoutingInterface(LoopRoutingPortInterface, Protocol):
    """The in-memory implementation of the loop routing port."""
