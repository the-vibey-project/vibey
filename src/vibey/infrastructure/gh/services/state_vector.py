# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from vibey.infrastructure.gh.models.coordinate import Coordinate
from vibey.infrastructure.gh.services.feasibility import Feasibility
from vibey.infrastructure.gh.services.interfaces.state_vector_interface import StateVectorInterface


@dataclass(frozen=True)
class StateVector(StateVectorInterface):
    """All eighteen coordinates, exactly once each, in the paper's order."""

    coordinates: tuple[Coordinate, ...]

    def __post_init__(self) -> None:
        names = [c.name for c in self.coordinates]
        expected = [f"{m}.{p}" for m in Feasibility.MATERIALS for p in Feasibility.PROPERTIES]
        if sorted(names) != sorted(expected):
            raise ValueError("a state vector holds each of the eighteen coordinates exactly once")
        order = {name: index for index, name in enumerate(expected)}
        object.__setattr__(
            self, "coordinates", tuple(sorted(self.coordinates, key=lambda c: order[c.name]))
        )

    @classmethod
    def unknown(cls, measured_at: float | None = None) -> StateVector:
        """Every coordinate unknown, each naming what would measure it."""
        return cls(
            tuple(
                Coordinate(
                    material=m,
                    prop=p,
                    value=None,
                    source=f"unmeasured — would come from {Feasibility.MEASURED_BY[(m, p)]}",
                    measured_at=measured_at,
                )
                for m in Feasibility.MATERIALS
                for p in Feasibility.PROPERTIES
            )
        )

    def get(self, material: str, prop: str) -> Coordinate:
        for coordinate in self.coordinates:
            if coordinate.material == material and coordinate.prop == prop:
                return coordinate
        raise KeyError(f"{material}.{prop}")

    def with_measurements(self, measurements: Iterable[Coordinate]) -> StateVector:
        """This state with each given coordinate replacing its unknown (or older) reading."""
        replacing = {c.name: c for c in measurements}
        return StateVector(tuple(replacing.get(c.name, c) for c in self.coordinates))

    @property
    def measured(self) -> int:
        return sum(1 for c in self.coordinates if c.known)

    @property
    def confidence(self) -> float:
        """The fraction of the eighteen that were actually measured."""
        return round(self.measured / len(self.coordinates), 4)
