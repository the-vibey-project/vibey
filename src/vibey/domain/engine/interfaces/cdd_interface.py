# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contracts for the CDD distance and its trajectory classifier.

Mirrors `vibey/domain/cdd.py` (ADR-0016). Interfaces declare; they never consume. The domain types
are imported only under TYPE_CHECKING, never at run time.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.cdd import CddDistance, Trajectory


@runtime_checkable
class CddDistanceInterface(Protocol):
    """D(R): four parts, any of which may be unknown."""

    @property
    def known_total(self) -> int:
        """The sum of the known parts."""
        ...

    @property
    def unknowns(self) -> int:
        """How many parts are unknown."""
        ...

    def to_payload(self) -> dict[str, int | None]: ...


@runtime_checkable
class TrajectoryClassifierInterface(Protocol):
    """Classifies how an iteration moved D(R)."""

    def classify(self, previous: CddDistance | None, current: CddDistance) -> Trajectory: ...
