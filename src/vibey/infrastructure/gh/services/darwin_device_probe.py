# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import re
from typing import Any

from vibey.infrastructure.gh.services.device_probe import DeviceProbe
from vibey.infrastructure.gh.services.interfaces.darwin_device_probe_interface import (
    DarwinDeviceProbeInterface,
)
from vibey.infrastructure.gh.services.interfaces.device_probe_interface import DeviceProbeInterface
from vibey.infrastructure.gh.services.slots import Slots


class DarwinDeviceProbe(DeviceProbe, DeviceProbeInterface, DarwinDeviceProbeInterface):
    """macOS states itself through `sysctl`, `system_profiler` and `sw_vers`. A sandboxed
    caller may be refused `sysctl` but not `system_profiler`, so the hardware report is the
    fallback for the three fields `sysctl` would have given."""

    def __init__(self, run: Slots.Runner | None = None) -> None:
        self._run = run or Slots._run

    def machine(self) -> dict[str, Any]:
        hardware = self._run(["sysctl", "-n", "hw.model"]).strip()
        processor = self._run(["sysctl", "-n", "machdep.cpu.brand_string"]).strip()
        raw_memory = self._run(["sysctl", "-n", "hw.memsize"]).strip()
        memory = int(raw_memory) if raw_memory.isdigit() else 0
        if not (hardware and processor and memory):
            profile = self._run(["system_profiler", "SPHardwareDataType"])
            hardware = hardware or self.field(profile, "Model Identifier")
            processor = processor or self.field(profile, "Chip")
            stated = re.match(r"(\d+)\s*GB", self.field(profile, "Memory"))
            memory = memory or (int(stated.group(1)) * 2**30 if stated else 0)
        displays = self._run(["system_profiler", "SPDisplaysDataType"])
        chipset = self.field(displays, "Chipset Model")
        cores = self.field(displays, "Total Number of Cores")
        accelerator = f"{chipset} GPU, {cores} cores" if chipset and cores else chipset or "none"
        name = self._run(["sw_vers", "-productName"]).strip()
        release = self._run(["sw_vers", "-productVersion"]).strip()
        return {
            "hardware": hardware,
            "processor": processor,
            "memory_bytes": memory,
            "accelerator": accelerator,
            "os": f"{name} {release}".strip(),
        }
