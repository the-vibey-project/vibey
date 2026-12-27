# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.coordinate import Coordinate


@runtime_checkable
class StateVectorInterface(Protocol):
    coordinates: tuple[Coordinate, ...]

    @classmethod
    def unknown(cls, measured_at: float | None = ...) -> StateVectorInterface: ...

    def get(self, material: str, prop: str) -> Coordinate: ...

    def with_measurements(self, measurements: Sequence[Coordinate]) -> StateVectorInterface: ...

    @property
    def measured(self) -> int: ...

    @property
    def confidence(self) -> float: ...
