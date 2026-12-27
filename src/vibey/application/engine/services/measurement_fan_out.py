# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING

from vibey.application.engine.services.interfaces.measurement_fan_out_interface import (
    MeasurementFanOutInterface,
)
from vibey.application.engine.services.interfaces.measurement_port_interface import (
    MeasurementPortInterface,
)

if TYPE_CHECKING:
    from vibey.domain.engine.models.measurement import Measurement


class MeasurementFanOut(MeasurementFanOutInterface):
    """One measurement port over several sinks, awaited in the order given.

    A sink's failure propagates at once and the later sinks are not called: the
    composition root puts the ledger sink first, so a measurement never reaches
    telemetry without having reached the ledger (a design choice of this class).
    Nothing is caught, so cancellation skips the later sinks too.
    """

    def __init__(self, sinks: Sequence[MeasurementPortInterface]) -> None:
        if not sinks:
            raise ValueError("a measurement fan-out needs at least one sink")
        if any(isinstance(sink, MeasurementFanOut) for sink in sinks):
            raise ValueError("a measurement fan-out cannot nest: it would hide the sink order")
        self._sinks = tuple(sinks)

    @property
    def sinks(self) -> tuple[MeasurementPortInterface, ...]:
        return self._sinks

    async def record(self, measurement: Measurement) -> None:
        for sink in self._sinks:
            await sink.record(measurement)
