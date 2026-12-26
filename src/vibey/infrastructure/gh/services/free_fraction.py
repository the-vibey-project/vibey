# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from vibey.infrastructure.gh.models.machine import Machine
from vibey.infrastructure.gh.services.interfaces.free_fraction_interface import (
    FreeFractionInterface,
)


class FreeFraction(FreeFractionInterface):
    """What a new process could get over the total, from the fit's own reading."""

    def of(self, machine: Machine) -> float | None:
        if not machine.readable or machine.total_gb <= 0:
            return None
        return round(min(max(machine.free_gb / machine.total_gb, 0.0), 1.0), 4)
