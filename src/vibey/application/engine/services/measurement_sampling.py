# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from vibey.application.engine.services.interfaces.measurement_port_interface import (
    MeasurementPortInterface,
)
from vibey.application.engine.services.interfaces.measurement_sampling_interface import (
    MeasurementSamplingInterface,
)
from vibey.application.engine.services.interfaces.measurement_source_interface import (
    MeasurementSourceInterface,
)


class MeasurementSampling(MeasurementSamplingInterface):
    """One round of sampling: what a source collects goes to the measurement port."""

    def __init__(self, port: MeasurementPortInterface) -> None:
        self._port = port

    async def sample(self, source: MeasurementSourceInterface) -> int:
        collected = await source.collect()
        for measurement in collected:
            await self._port.record(measurement)
        return len(collected)
