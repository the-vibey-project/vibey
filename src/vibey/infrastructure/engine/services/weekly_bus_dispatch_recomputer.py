# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import time
from pathlib import Path

from vibey.application.engine.services.interfaces.bus_port_interface import BusPortInterface
from vibey.infrastructure.engine.services.bus_dispatch_benchmark import BusDispatchBenchmark
from vibey.infrastructure.engine.services.interfaces.weekly_bus_dispatch_recomputer_interface import (
    WeeklyBusDispatchRecomputerInterface,
)


class WeeklyBusDispatchRecomputer(WeeklyBusDispatchRecomputerInterface):
    """Recompute a bus winner at most once per seven days."""

    WEEK_SECONDS = 7 * 24 * 60 * 60

    def __init__(self, bus: BusPortInterface, path: Path, *, hybrid_concurrency: int = 4) -> None:
        self._bus = bus
        self._path = path
        self._benchmark = BusDispatchBenchmark(hybrid_concurrency=hybrid_concurrency)

    async def run_once_if_due(self) -> bool:
        try:
            due = time.time() - self._path.stat().st_mtime >= self.WEEK_SECONDS
        except OSError:
            due = True
        if not due:
            return False
        result = await self._benchmark.run(self._bus)
        self._benchmark.save(result, self._path)
        return True
