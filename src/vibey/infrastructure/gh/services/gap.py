# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.infrastructure.gh.services.feasibility import Feasibility
from vibey.infrastructure.gh.services.interfaces.gap_interface import GapInterface


@dataclass(frozen=True)
class Gap(GapInterface):
    """A required coordinate that is either measured short (`no`) or unmeasured
    (`unknown`) at one stage."""

    stage: str
    material: str
    prop: str
    minimum: float
    value: float | None
    source: str

    @property
    def name(self) -> str:
        return f"{self.material}.{self.prop}"

    @property
    def verdict(self) -> str:
        return Feasibility.UNKNOWN if self.value is None else Feasibility.NO

    def describe(self) -> str:
        reading = "unknown" if self.value is None else f"{self.value:g}"
        return f"{self.name} {reading} < {self.minimum:g} at '{self.stage}' ({self.source})"
