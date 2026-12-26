# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from typing import Final

from vibey.infrastructure.gh.models.pressure_reading import PressureReading
from vibey.infrastructure.gh.services.free_fraction import FreeFraction
from vibey.infrastructure.gh.services.interfaces.linux_pressure_sampler_interface import (
    LinuxPressureSamplerInterface,
)
from vibey.infrastructure.gh.services.interfaces.memory_sampler_interface import (
    MemorySamplerInterface,
)
from vibey.infrastructure.gh.services.interfaces.text_file_reader_interface import (
    TextFileReaderInterface,
)
from vibey.infrastructure.gh.services.linux_memory_sampler import LinuxMemorySampler
from vibey.infrastructure.gh.services.text_file_reader import TextFileReader


class LinuxPressureSampler(LinuxPressureSamplerInterface):
    """Pressure on Linux, from the kernel's own files.

    Free memory is the fit's cgroup-aware reading (10.e). Every path is a default a
    caller may replace (12.c), and a file that says nothing gives `None`.
    """

    VMSTAT_PATH: Final = "/proc/vmstat"
    LOADAVG_PATH: Final = "/proc/loadavg"
    CPU_ONLINE_PATH: Final = "/sys/devices/system/cpu/online"
    # cgroup v2; under a cgroup namespace this is the container's own.
    CGROUP_CPU_MAX_PATH: Final = "/sys/fs/cgroup/cpu.max"
    THERMAL_ZONE: Final = "/sys/class/thermal/thermal_zone0"

    def __init__(
        self,
        reader: TextFileReaderInterface | None = None,
        *,
        machine_sampler: MemorySamplerInterface | None = None,
        vmstat_path: str = VMSTAT_PATH,
        loadavg_path: str = LOADAVG_PATH,
        cpu_online_path: str = CPU_ONLINE_PATH,
        cgroup_cpu_max_path: str = CGROUP_CPU_MAX_PATH,
        thermal_zone: str = THERMAL_ZONE,
    ) -> None:
        self._reader: TextFileReaderInterface = TextFileReader() if reader is None else reader
        self._machines: MemorySamplerInterface = (
            LinuxMemorySampler(self._reader) if machine_sampler is None else machine_sampler
        )
        self._vmstat_path = vmstat_path
        self._loadavg_path = loadavg_path
        self._cpu_online_path = cpu_online_path
        self._cgroup_cpu_max_path = cgroup_cpu_max_path
        self._thermal_zone = thermal_zone

    def sample(self) -> PressureReading:
        return PressureReading(
            free_fraction=FreeFraction().of(self._machines.sample()),
            swapouts=self._swapouts(),
            load_1m=self._load(),
            cpus=self._cpus(),
            thermal=self._thermal(),
            platform="linux",
        )

    def _fields(self, path: str) -> list[str]:
        return (self._reader.read(path) or "").split()

    def _swapouts(self) -> int | None:
        for line in (self._reader.read(self._vmstat_path) or "").splitlines():
            parts = line.split()
            if len(parts) == 2 and parts[0] == "pswpout" and parts[1].isdigit():
                return int(parts[1])
        return None

    def _load(self) -> float | None:
        fields = self._fields(self._loadavg_path)
        try:
            return float(fields[0]) if fields else None
        except ValueError:
            return None

    def _online(self) -> int | None:
        """How many CPUs the kernel lists online, as `N` and `N-M` parts."""
        count = 0
        for part in (self._reader.read(self._cpu_online_path) or "").strip().split(","):
            first, dash, last = part.partition("-")
            end = last if dash else first
            if not (first.isdigit() and end.isdigit()) or int(end) < int(first):
                return None
            count += int(end) - int(first) + 1
        return count

    def _quota(self) -> float | None:
        fields = self._fields(self._cgroup_cpu_max_path)
        if len(fields) != 2 or not all(f.isdigit() for f in fields) or int(fields[1]) == 0:
            return None
        return round(int(fields[0]) / int(fields[1]), 4)

    def _cpus(self) -> float | None:
        online, quota = self._online(), self._quota()
        if quota is not None and (online is None or quota < online):
            return quota
        return None if online is None else float(online)

    def _thermal(self) -> float | None:
        temp = (self._reader.read(f"{self._thermal_zone}/temp") or "").strip()
        trip = (self._reader.read(f"{self._thermal_zone}/trip_point_0_temp") or "").strip()
        if not (temp.isdigit() and trip.isdigit()):
            return None
        return 1.0 if int(temp) < int(trip) else 0.0
