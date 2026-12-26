# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Which vendors made this machine's display GPUs, read from the kernel's PCI tree (#616).

vibey-gh's `LinuxDeviceProbe` also reads sysfs, but only AMD cards with a driver bound, for a
benchmark fingerprint (10.e, the capability gap): choosing a package needs every vendor, on a
fresh host whose driver is not yet loaded, which only `/sys/bus/pci/devices` shows. Its file
reader is reused here.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Final

from vibey.domain.engine.models.gpu_vendor import GpuVendor
from vibey.infrastructure.engine.services.interfaces.sysfs_gpu_probe_interface import (
    SysfsGpuProbeInterface,
)
from vibey.infrastructure.gh.services.interfaces.text_file_reader_interface import (
    TextFileReaderInterface,
)
from vibey.infrastructure.gh.services.text_file_reader import TextFileReader


class SysfsGpuProbe(SysfsGpuProbeInterface):
    _VENDORS: Final[Mapping[str, GpuVendor]] = {
        "0x10de": GpuVendor.NVIDIA,
        "0x1002": GpuVendor.AMD,
        "0x8086": GpuVendor.INTEL,
    }
    #: PCI base class 0x03 is "display controller".
    _DISPLAY_CLASS: Final = "0x03"

    def __init__(
        self, *, root: Path = Path("/"), reader: TextFileReaderInterface | None = None
    ) -> None:
        self._devices = root / "sys/bus/pci/devices"
        self._reader: TextFileReaderInterface = reader or TextFileReader()

    def vendors(self) -> tuple[GpuVendor, ...]:
        if not self._devices.is_dir():
            return (GpuVendor.UNKNOWN,)
        found = (self._vendor_of(device) for device in sorted(self._devices.glob("*")))
        distinct = tuple(dict.fromkeys(vendor for vendor in found if vendor is not None))
        return distinct or (GpuVendor.NONE,)

    def _vendor_of(self, device: Path) -> GpuVendor | None:
        """None for a device that is not a display, or cannot be read."""
        kind = self._read(device / "class")
        if kind is None or not kind.startswith(self._DISPLAY_CLASS):
            return None
        vendor = self._read(device / "vendor")
        return None if vendor is None else self._VENDORS.get(vendor, GpuVendor.UNKNOWN)

    def _read(self, path: Path) -> str | None:
        text = self._reader.read(str(path))
        return None if text is None else text.strip().lower()
