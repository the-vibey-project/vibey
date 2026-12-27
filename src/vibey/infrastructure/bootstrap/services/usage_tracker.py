# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import threading
from typing import Any

from vibey.infrastructure.bootstrap.models.usage_record import UsageRecord
from vibey.infrastructure.bootstrap.services.counters import Counters
from vibey.infrastructure.bootstrap.services.interfaces.usage_tracker_interface import (
    UsageTrackerInterface,
)


class UsageTracker(UsageTrackerInterface):
    """Generalized multi-service usage meter."""

    def __init__(self) -> None:
        self._records: list[UsageRecord] = []
        self._lock = threading.Lock()

    def track(self, service: str, units: float, unit_type: str) -> None:
        with self._lock:
            self._records.append(UsageRecord(service=service, units=units, unit_type=unit_type))
        Counters.bump_counter(f"governance.usage.{service}.{unit_type}", int(units))

    def snapshot(self) -> list[dict[str, Any]]:
        with self._lock:
            return [
                {
                    "service": r.service,
                    "units": r.units,
                    "unit_type": r.unit_type,
                    "timestamp": r.timestamp,
                }
                for r in self._records
            ]
