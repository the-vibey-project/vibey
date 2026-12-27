# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""ETERNITY on this host: the gate a worker asks, and what it can say about itself."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.eternity_gate_interface import (
    EternityGateInterface,
)


@runtime_checkable
class HostEternityGateInterface(EternityGateInterface, Protocol):
    def describe(self) -> list[str]:
        """The envelope, what the host reads now, and the lane, without taking it."""
        ...
