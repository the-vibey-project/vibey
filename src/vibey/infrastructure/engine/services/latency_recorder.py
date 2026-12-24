# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Surface latencies in the family's histogram, so its metrics snapshot shows them."""

from __future__ import annotations

from vibey.infrastructure.bootstrap.services._latency_samples import _LatencySamples
from vibey.infrastructure.engine.services.interfaces.latency_recorder_interface import (
    LatencyRecorderInterface,
)


class LatencyRecorder(LatencyRecorderInterface):
    def record(self, operation: str, seconds: float, *, error: bool) -> None:
        _LatencySamples._record_latency(operation, seconds, error=error, slow=False)
