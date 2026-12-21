# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The bus dispatch seam.

Mirrors `vibey/infrastructure/bus/dispatch.py` (ADR-0016, ADR-0074). Interfaces declare;
they never consume.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.bus_port_interface import BusPortInterface


@runtime_checkable
class BusDispatchAdapterInterface(BusPortInterface, Protocol):
    """A concurrency policy over a bus that leaves the bus's semantics unchanged."""

    mode: str
