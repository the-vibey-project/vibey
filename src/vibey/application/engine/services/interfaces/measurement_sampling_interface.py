# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The contract of `MeasurementSampling`; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.measurement_source_interface import (
    MeasurementSourceInterface,
)


@runtime_checkable
class MeasurementSamplingInterface(Protocol):
    async def sample(self, source: MeasurementSourceInterface) -> int:
        """Record everything `source` collects; return how many were recorded."""
        ...
