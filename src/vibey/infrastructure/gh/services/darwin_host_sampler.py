# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import re
import time
from collections.abc import Callable

from vibey.infrastructure.gh.models.host_sample import HostSample
from vibey.infrastructure.gh.services.interfaces.darwin_host_sampler_interface import (
    DarwinHostSamplerInterface,
)
from vibey.infrastructure.gh.services.interfaces.host_memory_sampler_interface import (
    HostMemorySamplerInterface,
)
from vibey.infrastructure.gh.services.slots import Slots


class DarwinHostSampler(DarwinHostSamplerInterface, HostMemorySamplerInterface):
    """`vm_stat` for wired pages and swap counters; `memory_pressure -Q` for the free share."""

    def __init__(
        self, run: Slots.Runner | None = None, clock: Callable[[], float] = time.monotonic
    ):
        self._run = run or Slots._run
        self._clock = clock

    def sample(self) -> HostSample:
        stat = self._run(["vm_stat"])
        page = re.search(r"page size of (\d+) bytes", stat)
        counters = {
            key.strip().strip('"'): int(value.strip().rstrip("."))
            for key, _, value in (line.partition(":") for line in stat.splitlines())
            if value.strip().rstrip(".").isdigit()
        }
        pressure = re.search(r"free percentage:\s*(\d+)%", self._run(["memory_pressure", "-Q"]))
        page_bytes = int(page.group(1)) if page else 4096
        return HostSample(
            at=self._clock(),
            wired_bytes=counters.get("Pages wired down", 0) * page_bytes,
            free_percent=float(pressure.group(1)) if pressure else None,
            swapins=counters.get("Swapins", 0),
            swapouts=counters.get("Swapouts", 0),
            page_bytes=page_bytes,
            readable="Pages wired down" in counters,
        )
