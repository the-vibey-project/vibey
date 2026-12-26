# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `MeasurementSeries` offers; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.measurement import Measurement


@runtime_checkable
class MeasurementSeriesInterface(Protocol):
    def unique(self, measurements: Sequence[Measurement]) -> tuple[Measurement, ...]:
        """The first occurrence of each measurement id, order kept."""
        ...
