# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The RabbitMQ bus seam.

Mirrors `vibey/infrastructure/bus/rabbitmq.py` (ADR-0016). Interfaces declare;
they never consume.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.bus_port_interface import BusPortInterface


@runtime_checkable
class RabbitMqBusAdapterInterface(BusPortInterface, Protocol):
    """The self-hosted RabbitMQ implementation of the Bus port."""
