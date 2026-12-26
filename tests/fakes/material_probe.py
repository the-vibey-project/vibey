# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A material probe that answers fixed coordinates (#800)."""

from collections.abc import Sequence
from dataclasses import replace

from vibey.infrastructure.gh.models.coordinate import Coordinate
from vibey.infrastructure.gh.services.interfaces.stage_interface import StageInterface


class ScriptedMaterialProbe:
    """Implements `MaterialProbeInterface`: the same coordinates every time, stamped with the
    estimate's moment, and every call kept as `(stage names, offline, at)`."""

    def __init__(self, *coordinates: Coordinate) -> None:
        self.coordinates = coordinates
        self.calls: list[tuple[tuple[str, ...], bool, float]] = []

    def measure(
        self, stages: Sequence[StageInterface], *, offline: bool, at: float
    ) -> tuple[Coordinate, ...]:
        self.calls.append((tuple(stage.name for stage in stages), offline, at))
        return tuple(replace(coordinate, measured_at=at) for coordinate in self.coordinates)
