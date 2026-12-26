# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`SysfsGpuProbe` over a made-up PCI tree (#616). Nothing reads the real `/sys`."""

from __future__ import annotations

from pathlib import Path

from tests.fakes.gpu import FixedGpuProbe
from vibey.domain.engine.models.gpu_vendor import GpuVendor
from vibey.infrastructure.engine.services.interfaces.sysfs_gpu_probe_interface import (
    SysfsGpuProbeInterface,
)
from vibey.infrastructure.engine.services.sysfs_gpu_probe import SysfsGpuProbe


def _device(root: Path, name: str, kind: str | None, vendor: str | None) -> Path:
    device = root / "sys/bus/pci/devices" / name
    device.mkdir(parents=True)
    if kind is not None:
        (device / "class").write_text(f"{kind}\n")
    if vendor is not None:
        (device / "vendor").write_text(f"{vendor}\n")
    return device


def test_one_nvidia_display(tmp_path: Path) -> None:
    _device(tmp_path, "0000:01:00.0", "0x030000", "0x10DE")
    assert SysfsGpuProbe(root=tmp_path).vendors() == (GpuVendor.NVIDIA,)


def test_display_vendors_are_distinct_and_in_path_order(tmp_path: Path) -> None:
    _device(tmp_path, "0000:00:02.0", "0x030000", "0x8086")
    _device(tmp_path, "0000:01:00.0", "0x030200", "0x10de")
    _device(tmp_path, "0000:02:00.0", "0x030000", "0x10de")
    _device(tmp_path, "0000:03:00.0", "0x038000", "0x1002")
    _device(tmp_path, "0000:04:00.0", "0x030000", "0x1234")
    assert SysfsGpuProbe(root=tmp_path).vendors() == (
        GpuVendor.INTEL,
        GpuVendor.NVIDIA,
        GpuVendor.AMD,
        GpuVendor.UNKNOWN,
    )


def test_non_display_devices_are_ignored(tmp_path: Path) -> None:
    _device(tmp_path, "0000:01:00.0", "0x020000", "0x10de")
    assert SysfsGpuProbe(root=tmp_path).vendors() == (GpuVendor.NONE,)


def test_an_empty_bus_has_no_gpu(tmp_path: Path) -> None:
    (tmp_path / "sys/bus/pci/devices").mkdir(parents=True)
    assert SysfsGpuProbe(root=tmp_path).vendors() == (GpuVendor.NONE,)


def test_an_unreadable_device_is_skipped(tmp_path: Path) -> None:
    (_device(tmp_path, "0000:01:00.0", "0x030000", None) / "vendor").mkdir()
    _device(tmp_path, "0000:02:00.0", None, "0x10de")
    _device(tmp_path, "0000:03:00.0", "0x030000", "0x1002")
    assert SysfsGpuProbe(root=tmp_path).vendors() == (GpuVendor.AMD,)


def test_no_sysfs_is_unknown(tmp_path: Path) -> None:
    assert SysfsGpuProbe(root=tmp_path).vendors() == (GpuVendor.UNKNOWN,)


def test_probe_and_fake_satisfy_the_interface(tmp_path: Path) -> None:
    assert isinstance(SysfsGpuProbe(root=tmp_path), SysfsGpuProbeInterface)
    assert isinstance(FixedGpuProbe(()), SysfsGpuProbeInterface)
    assert FixedGpuProbe((GpuVendor.AMD,)).vendors() == (GpuVendor.AMD,)
