# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.infrastructure.gh.services.interfaces.resolved_location_interface import (
    ResolvedLocationInterface,
)


@dataclass(frozen=True)
class ResolvedLocation(ResolvedLocationInterface):
    """A place, where it came from, and how far it may be off."""

    latitude: float
    longitude: float
    source: str
    accuracy_km: float
    coarse: bool

    def describe(self) -> str:
        grain = "coarse" if self.coarse else "fine"
        return (
            f"{self.source} ({self.latitude:.2f}, {self.longitude:.2f};"
            f" about {self.accuracy_km:g} km, {grain})"
        )
