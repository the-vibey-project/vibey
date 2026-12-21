# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The RabbitMQ inspector seam.

Mirrors `vibey/infrastructure/bus/rabbitmq_inspector.py` (ADR-0016). Interfaces declare;
they never consume.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.bus_inspector_port_interface import (
    BusInspectorPortInterface,
)


@runtime_checkable
class RabbitMqBusInspectorInterface(BusInspectorPortInterface, Protocol):
    """The management API's view of one vhost, for the queue reaper."""
