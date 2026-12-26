# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `JsonlMeasurementSink` offers; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.measurement_port_interface import (
    MeasurementPortInterface,
)


@runtime_checkable
class JsonlMeasurementSinkInterface(MeasurementPortInterface, Protocol):
    @property
    def path(self) -> Path: ...
