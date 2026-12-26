# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A GPU probe with a fixed answer."""

from __future__ import annotations

from vibey.domain.engine.models.gpu_vendor import GpuVendor
from vibey.infrastructure.engine.services.interfaces.sysfs_gpu_probe_interface import (
    SysfsGpuProbeInterface,
)


class FixedGpuProbe(SysfsGpuProbeInterface):
    def __init__(self, vendors: tuple[GpuVendor, ...]) -> None:
        self._vendors = vendors

    def vendors(self) -> tuple[GpuVendor, ...]:
        return self._vendors
