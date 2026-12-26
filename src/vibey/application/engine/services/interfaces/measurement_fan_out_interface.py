# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The contract of `MeasurementFanOut`; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.measurement_port_interface import (
    MeasurementPortInterface,
)


@runtime_checkable
class MeasurementFanOutInterface(MeasurementPortInterface, Protocol):
    @property
    def sinks(self) -> tuple[MeasurementPortInterface, ...]: ...
