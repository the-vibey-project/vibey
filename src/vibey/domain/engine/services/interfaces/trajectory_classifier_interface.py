# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.trajectory import Trajectory


@runtime_checkable
class TrajectoryClassifierInterface(Protocol):
    """Classifies how an iteration moved D(R)."""

    def classify(self, previous: Any | None, current: Any) -> Trajectory: ...
