# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `FamilyTelemetryMeasurementSink` offers; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.measurement_port_interface import (
    MeasurementPortInterface,
)


@runtime_checkable
class FamilyTelemetryMeasurementSinkInterface(MeasurementPortInterface, Protocol):
    """The measurement port over the family's telemetry."""
