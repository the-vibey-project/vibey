# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import time
from collections.abc import Callable

from vibey.infrastructure.gh.models.host_sample import HostSample
from vibey.infrastructure.gh.services.interfaces.host_memory_sampler_interface import (
    HostMemorySamplerInterface,
)
from vibey.infrastructure.gh.services.interfaces.linux_host_sampler_interface import (
    LinuxHostSamplerInterface,
)
from vibey.infrastructure.gh.services.interfaces.text_file_reader_interface import (
    TextFileReaderInterface,
)
from vibey.infrastructure.gh.services.slots import Slots
from vibey.infrastructure.gh.services.text_file_reader import TextFileReader


class LinuxHostSampler(LinuxHostSamplerInterface, HostMemorySamplerInterface):
    """The kernel's own accounts. Linux has no "wired" figure; the nearest honest one is
    what cannot be reclaimed (`Unevictable`) plus what an NVIDIA accelerator holds, which is
    where a GPU-served model's weights and KV cache live on such a host."""

    def __init__(
        self,
        run: Slots.Runner | None = None,
        reader: TextFileReaderInterface | None = None,
        clock: Callable[[], float] = time.monotonic,
        page_bytes: int = 4096,
    ) -> None:
        self._run = run or Slots._run
        self._reader: TextFileReaderInterface = reader or TextFileReader()
        self._clock = clock
        self._page_bytes = page_bytes

    def sample(self) -> HostSample:
        meminfo = self._reader.read("/proc/meminfo") or ""
        fields = {
            key: int(value.split()[0])
            for key, _, value in (line.partition(":") for line in meminfo.splitlines())
            if value.split() and value.split()[0].isdigit()
        }
        vmstat_text = self._reader.read("/proc/vmstat") or ""
        vmstat = {
            parts[0]: int(parts[1])
            for parts in (line.split() for line in vmstat_text.splitlines())
            if len(parts) == 2 and parts[1].isdigit()
        }
        used = self._run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"])
        gpu_mib = sum(int(line.strip()) for line in used.splitlines() if line.strip().isdigit())
        total = fields.get("MemTotal", 0)
        return HostSample(
            at=self._clock(),
            wired_bytes=fields.get("Unevictable", 0) * 1024 + gpu_mib * 2**20,
            free_percent=round(100 * fields.get("MemAvailable", 0) / total, 1) if total else None,
            swapins=vmstat.get("pswpin", 0),
            swapouts=vmstat.get("pswpout", 0),
            page_bytes=self._page_bytes,
            readable=total > 0,
        )
