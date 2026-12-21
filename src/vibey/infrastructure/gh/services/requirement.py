# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.infrastructure.gh.services.feasibility import Feasibility
from vibey.infrastructure.gh.services.interfaces.requirement_interface import RequirementInterface


@dataclass(frozen=True)
class Requirement(RequirementInterface):
    """A stage needs this coordinate to reach at least `minimum` (0..1, 1 is peak)."""

    material: str
    prop: str
    minimum: float = Feasibility.DEFAULT_MINIMUM

    def __post_init__(self) -> None:
        # A requirement names a real coordinate or it constrains nothing; building a
        # throwaway Coordinate reuses its vocabulary check instead of repeating it.
        from vibey.infrastructure.gh.models.coordinate import Coordinate

        Coordinate(self.material, self.prop, self.minimum, source="requirement")

    @property
    def name(self) -> str:
        return f"{self.material}.{self.prop}"

    @classmethod
    def parse(cls, coordinate: str, minimum: float = Feasibility.DEFAULT_MINIMUM) -> Requirement:
        """`"agency.availability"` and a minimum, as `[estimate.requirements]` writes them."""
        material, _, prop = coordinate.partition(".")
        return cls(material, prop, float(minimum))
