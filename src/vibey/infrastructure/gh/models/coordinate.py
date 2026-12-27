# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class Coordinate:
    """One material-property pair: a value on 0..1, or `None` for unknown, and its source.

    `measured_at` is seconds since the epoch when the reading was taken. It may be set on
    an unknown coordinate too: an attempt that yielded nothing still happened at a time.
    """

    material: str
    prop: str
    value: float | None
    source: str
    measured_at: float | None = None

    def __post_init__(self) -> None:
        from vibey.infrastructure.gh.services.feasibility import Feasibility

        if self.material not in Feasibility.MATERIALS:
            raise ValueError(
                f"{self.material!r} is not a material; the six are {Feasibility.MATERIALS}"
            )
        if self.prop not in Feasibility.PROPERTIES:
            raise ValueError(
                f"{self.prop!r} is not a property; the three are {Feasibility.PROPERTIES}"
            )
        if self.value is not None and not (
            math.isfinite(self.value) and 0.0 <= self.value <= Feasibility.PEAK
        ):
            raise ValueError(f"{self.name} must be unknown or from 0 to 1: {self.value!r}")

    @property
    def name(self) -> str:
        return f"{self.material}.{self.prop}"

    @property
    def known(self) -> bool:
        return self.value is not None

    @property
    def distance(self) -> float | None:
        """This coordinate of the dilemma vector, `d = x* - x`, or `None` when unknown."""
        from vibey.infrastructure.gh.services.feasibility import Feasibility

        return None if self.value is None else round(Feasibility.PEAK - self.value, 6)
