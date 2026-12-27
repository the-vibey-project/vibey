# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A loop's measurements: one JSON line each, appended and never rewritten (8.g, ADR-0046).

The loop needs no database (ADR-0046 §2), so what only the loop sees -- switches, probes,
rejections, dead letters -- has this one sink, and a `loop_measured` log event beside it.
"""

from __future__ import annotations

import json
from pathlib import Path

import structlog

from vibey.application.engine.services.interfaces.logger_interface import LoggerInterface
from vibey.domain.engine.models.loop_measurement import LoopMeasurement
from vibey.infrastructure.engine.repositories.interfaces.loop_measurement_log_interface import (
    LoopMeasurementLogInterface,
)


class LoopMeasurementLog(LoopMeasurementLogInterface):
    """Measurements in `path`, one sorted JSON object per line."""

    def __init__(self, path: Path, *, logger: LoggerInterface | None = None) -> None:
        self._path = path
        self._log: LoggerInterface = (
            logger if logger is not None else structlog.get_logger(__name__)
        )

    @property
    def path(self) -> Path:
        return self._path

    def record(self, measurement: LoopMeasurement) -> None:
        record = measurement.to_record()
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with self._path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, sort_keys=True) + "\n")
        self._log.info("loop_measured", **record)
