# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The software probe's declared contract (#801; ADR-0016)."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.infrastructure.gh.services.interfaces.material_probe_interface import (
    MaterialProbeInterface,
)


@runtime_checkable
class SoftwareProbeInterface(MaterialProbeInterface, Protocol):
    """The software material: version drift against declared pins, and managed-automation
    drift."""

    @property
    def pins(self) -> tuple[tuple[str, str], ...]:
        """The `(distribution, version)` pairs this probe compares with what is installed."""
        ...
