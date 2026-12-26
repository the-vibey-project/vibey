# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The contract of the conductor's information probe."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.feasibility_probe_interface import (
    FeasibilityProbeInterface,
)


@runtime_checkable
class InformationProbeInterface(FeasibilityProbeInterface, Protocol):
    """The conductor's information probe (#134): whether the inputs the project's current
    phase needs are at hand."""
