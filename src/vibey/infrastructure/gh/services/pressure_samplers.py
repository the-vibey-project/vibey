# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from vibey.infrastructure.gh.services.darwin_pressure_sampler import DarwinPressureSampler
from vibey.infrastructure.gh.services.fit_support import FitSupport
from vibey.infrastructure.gh.services.interfaces.pressure_sampler_interface import (
    PressureSamplerInterface,
)
from vibey.infrastructure.gh.services.interfaces.pressure_samplers_interface import (
    PressureSamplersInterface,
)
from vibey.infrastructure.gh.services.linux_memory_sampler import LinuxMemorySampler
from vibey.infrastructure.gh.services.linux_pressure_sampler import LinuxPressureSampler


class PressureSamplers(PressureSamplersInterface):
    """The pressure sampler over the same memory sampler the fit chooses (10.e)."""

    def for_platform(self, platform_name: str = "") -> PressureSamplerInterface:
        machine = FitSupport.machine_sampler(platform_name)
        if isinstance(machine, LinuxMemorySampler):
            return LinuxPressureSampler(machine_sampler=machine)
        return DarwinPressureSampler(machine_sampler=machine)
