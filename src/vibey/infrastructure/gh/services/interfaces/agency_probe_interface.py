# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The agency probe's declared contract (#784; ADR-0016)."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.infrastructure.gh.services.interfaces.material_probe_interface import (
    MaterialProbeInterface,
)


@runtime_checkable
class AgencyProbeInterface(MaterialProbeInterface, Protocol):
    """The agency material as the forge states it: merge rights on the integration and
    release branches, ruleset bypass, and the token's scopes."""
