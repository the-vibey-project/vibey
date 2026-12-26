# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Callable
from typing import Final

from vibey.infrastructure.gh.models.pressure_reading import PressureReading
from vibey.infrastructure.gh.services.darwin_memory_sampler import DarwinMemorySampler
from vibey.infrastructure.gh.services.fit_support import FitSupport
from vibey.infrastructure.gh.services.free_fraction import FreeFraction
from vibey.infrastructure.gh.services.interfaces.darwin_pressure_sampler_interface import (
    DarwinPressureSamplerInterface,
)
from vibey.infrastructure.gh.services.interfaces.memory_sampler_interface import (
    MemorySamplerInterface,
)


class DarwinPressureSampler(DarwinPressureSamplerInterface):
    """Pressure on macOS, from `vm_stat`, `sysctl` and `pmset`.

    Commands go through the fit's own runner (10.e). Every command is a default a
    caller may replace (12.c), and a command that says nothing gives `None`.
    """

    VM_STAT: Final = ("vm_stat",)
    LOADAVG: Final = ("sysctl", "-n", "vm.loadavg")
    LOGICAL_CPUS: Final = ("sysctl", "-n", "hw.logicalcpu")
    THERMAL: Final = ("pmset", "-g", "therm")

    def __init__(
        self,
        runner: Callable[[tuple[str, ...]], str] | None = None,
        *,
        machine_sampler: MemorySamplerInterface | None = None,
        vm_stat: tuple[str, ...] = VM_STAT,
        loadavg: tuple[str, ...] = LOADAVG,
        logical_cpus: tuple[str, ...] = LOGICAL_CPUS,
        thermal: tuple[str, ...] = THERMAL,
    ) -> None:
        self._runner = self._run_through_fit if runner is None else runner
        self._machines: MemorySamplerInterface = (
            DarwinMemorySampler() if machine_sampler is None else machine_sampler
        )
        self._vm_stat = vm_stat
        self._loadavg = loadavg
        self._logical_cpus = logical_cpus
        self._thermal_argv = thermal

    @staticmethod
    def _run_through_fit(argv: tuple[str, ...]) -> str:
        """stdout of `argv`, or "": the fit calculus's own command runner."""
        return FitSupport._run(*argv)

    def sample(self) -> PressureReading:
        return PressureReading(
            free_fraction=FreeFraction().of(self._machines.sample()),
            swapouts=self._swapouts(),
            load_1m=self._load(),
            cpus=self._cpus(),
            thermal=self._thermal(),
            platform="darwin",
        )

    def _swapouts(self) -> int | None:
        for line in self._runner(self._vm_stat).splitlines():
            key, _, value = line.partition(":")
            digits = value.strip().rstrip(".")
            if key.strip() == "Swapouts" and digits.isdigit():
                return int(digits)
        return None

    def _load(self) -> float | None:
        fields = self._runner(self._loadavg).replace("{", " ").replace("}", " ").split()
        try:
            return float(fields[0]) if fields else None
        except ValueError:
            return None

    def _cpus(self) -> float | None:
        text = self._runner(self._logical_cpus).strip()
        return float(text) if text.isdigit() and int(text) > 0 else None

    def _thermal(self) -> float | None:
        for line in self._runner(self._thermal_argv).splitlines():
            key, _, value = line.partition("=")
            digits = value.strip()
            if key.strip() == "CPU_Speed_Limit" and digits.isdigit():
                return round(min(int(digits), 100) / 100, 4)
        return None
