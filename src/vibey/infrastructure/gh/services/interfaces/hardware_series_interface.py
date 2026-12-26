# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The hardware series' declared contract (#797; ADR-0016)."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.infrastructure.gh.services.interfaces.material_probe_interface import (
    MaterialProbeInterface,
)


@runtime_checkable
class HardwareSeriesInterface(MaterialProbeInterface, Protocol):
    """The hardware material's stability and reliability, judged over the rolling series of
    pressure samples kept in the fit journal."""
