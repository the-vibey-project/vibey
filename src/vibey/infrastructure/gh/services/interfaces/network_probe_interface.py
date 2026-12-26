# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The network probe's declared contract (#799; ADR-0016)."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.infrastructure.gh.services.interfaces.material_probe_interface import (
    MaterialProbeInterface,
)


@runtime_checkable
class NetworkProbeInterface(MaterialProbeInterface, Protocol):
    """The network material: declared endpoints sampled for reachability, loss and latency
    steadiness."""
