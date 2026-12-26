# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Measurements for a process with no database (8.g, #648): they go to the family's
digest-chained log, which a later ingest moves into the ledger."""

from __future__ import annotations

import asyncio
from pathlib import Path

from vibey.domain.engine.models.measurement import Measurement
from vibey.domain.engine.services.interfaces.measurement_codec_interface import (
    MeasurementCodecInterface,
)
from vibey.domain.engine.services.measurement_codec import MeasurementCodec
from vibey.infrastructure.engine.services.interfaces.jsonl_measurement_sink_interface import (
    JsonlMeasurementSinkInterface,
)
from vibey.infrastructure.gh.repositories.interfaces.measurement_log_interface import (
    MeasurementLogInterface,
)
from vibey.infrastructure.gh.repositories.measurement_log import MeasurementLog


class JsonlMeasurementSink(JsonlMeasurementSinkInterface):
    def __init__(
        self,
        path: Path,
        *,
        log: MeasurementLogInterface | None = None,
        codec: MeasurementCodecInterface | None = None,
    ) -> None:
        self._path = path
        self._log = log if log is not None else MeasurementLog()
        self._codec = codec if codec is not None else MeasurementCodec()

    @property
    def path(self) -> Path:
        return self._path

    async def record(self, measurement: Measurement) -> None:
        # A log cannot carry the event columns a scope becomes: dropping them would misfile it.
        if measurement.scope is not None:
            raise ValueError(
                "a measurement log keeps no project scope; "
                "record scoped measurements through the ledger sink"
            )
        payload = self._codec.encode(measurement)
        await asyncio.to_thread(self._log.append, payload, self._path)
