# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import re
from typing import Any

from vibey.infrastructure.gh.services.device_probe import DeviceProbe
from vibey.infrastructure.gh.services.interfaces.device_probe_interface import DeviceProbeInterface
from vibey.infrastructure.gh.services.interfaces.linux_device_probe_interface import (
    LinuxDeviceProbeInterface,
)
from vibey.infrastructure.gh.services.interfaces.text_file_reader_interface import (
    TextFileReaderInterface,
)
from vibey.infrastructure.gh.services.slots import Slots
from vibey.infrastructure.gh.services.text_file_reader import TextFileReader


class LinuxDeviceProbe(DeviceProbe, DeviceProbeInterface, LinuxDeviceProbeInterface):
    """Linux states itself through the kernel's files, `nvidia-smi` where there is an NVIDIA
    accelerator, `/sys/class/drm` where there is an AMD one, and `/etc/os-release` -- the same on Ubuntu 26.04, Arch and a container.
    A container's memory is the cgroup's limit, not the host's; that refinement is
    `vibey.infrastructure.gh.services.linux_memory_sampler.LinuxMemorySampler`'s and joins here when a Linux host is first measured
    (#1116)."""

    def __init__(
        self, run: Slots.Runner | None = None, reader: TextFileReaderInterface | None = None
    ) -> None:
        self._run = run or Slots._run
        self._reader: TextFileReaderInterface = reader or TextFileReader()

    def machine(self) -> dict[str, Any]:
        hardware = (self._reader.read("/sys/devices/virtual/dmi/id/product_name") or "").strip()
        cpuinfo = self._reader.read("/proc/cpuinfo") or ""
        processor = self.field(cpuinfo, "model name") or self.field(cpuinfo, "Model")
        meminfo = self._reader.read("/proc/meminfo") or ""
        total = re.search(r"^MemTotal:\s*(\d+)\s*kB", meminfo, re.MULTILINE)
        gpus = "\n".join(
            part
            for part in (
                self._run(
                    ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"]
                ).strip(),
                *self._amd_accelerators(),
            )
            if part
        )
        release = self._reader.read("/etc/os-release") or ""
        pretty = re.search(r'^PRETTY_NAME="?([^"\n]*)"?', release, re.MULTILINE)
        return {
            "hardware": hardware,
            "processor": processor,
            "memory_bytes": int(total.group(1)) * 1024 if total else 0,
            "accelerator": "; ".join(line.strip() for line in gpus.splitlines()) or "none",
            "os": pretty.group(1) if pretty else "",
        }

    def _amd_accelerators(self) -> list[str]:
        """AMD GPUs the kernel's `amdgpu` driver reports, as `name, N MiB` like `nvidia-smi`.

        `/sys/class/drm/cardN/device/` holds `vendor` (0x1002 is AMD), `mem_info_vram_total`
        in bytes and, on some cards, `product_name`. Card numbers are not contiguous (an
        integrated GPU can be card0 and the discrete one card1), so every index up to
        `DRM_CARD_LIMIT` is tried and a missing file is skipped. A card with no readable
        VRAM figure is left out, never reported with a guessed one."""
        found: list[str] = []
        for index in range(Slots.DRM_CARD_LIMIT):
            base = f"/sys/class/drm/card{index}/device"
            if (self._reader.read(f"{base}/vendor") or "").strip().lower() != Slots.AMD_PCI_VENDOR:
                continue
            vram = (self._reader.read(f"{base}/mem_info_vram_total") or "").strip()
            if not vram.isdigit() or int(vram) == 0:
                continue
            device = (self._reader.read(f"{base}/device") or "").strip()
            name = (self._reader.read(f"{base}/product_name") or "").strip() or (
                f"AMD GPU {device}" if device else "AMD GPU"
            )
            found.append(f"{name}, {int(vram) // 2**20} MiB")
        return found
