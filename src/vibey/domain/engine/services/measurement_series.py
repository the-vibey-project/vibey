# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from collections.abc import Sequence
from uuid import UUID

from vibey.domain.engine.models.measurement import Measurement
from vibey.domain.engine.services.interfaces.measurement_series_interface import (
    MeasurementSeriesInterface,
)


class MeasurementSeries(MeasurementSeriesInterface):
    """Reads a series of measurements in which one may appear twice."""

    def unique(self, measurements: Sequence[Measurement]) -> tuple[Measurement, ...]:
        """The first occurrence of each id, order kept: a log ingested twice is read once."""
        first: dict[UUID, Measurement] = {}
        for measurement in measurements:
            first.setdefault(measurement.measurement_id, measurement)
        return tuple(first.values())
