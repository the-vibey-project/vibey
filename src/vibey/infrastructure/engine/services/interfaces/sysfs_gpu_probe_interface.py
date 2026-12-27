# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The seam of the GPU vendor probe (#616, ADR-0016). Interfaces declare; they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.gpu_vendor import GpuVendor


@runtime_checkable
class SysfsGpuProbeInterface(Protocol):
    def vendors(self) -> tuple[GpuVendor, ...]:
        """The distinct display-GPU vendors, first seen first."""
        ...
