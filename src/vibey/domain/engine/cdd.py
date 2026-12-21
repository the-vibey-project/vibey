# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The CDD distance D(R) and the trajectory an iteration took (ADR-0039, sub-doctrine 9.c).

Every iteration of the enclosing development loop "explicitly classifies the trajectory as
converging, neutral or diverging". The distance it classifies is

    D(R) = unverified criteria + failing checks + unresolved blockers
           + unreviewed or unrelated repository changes

measured at four scopes: project, phase, epic and item. A part that was not measured is `None`:
reported, never counted as zero, because "unknown parent context remains unknown and is reported,
never invented". A verdict is never completion evidence by itself; this module only names what an
iteration moved.

Pure: no I/O, no clock. Recording a trajectory is the build loop's job.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Final, Self

from vibey.domain.engine.interfaces.cdd_interface import TrajectoryClassifierInterface

__all__ = [
    "TRAJECTORIES",
    "CddDistance",
    "CddScope",
    "Trajectory",
    "TrajectoryClassifier",
]


class CddScope(StrEnum):
    """The scale at which D(R) is measured."""

    PROJECT = "project"
    PHASE = "phase"
    EPIC = "epic"
    ITEM = "item"


class Trajectory(StrEnum):
    """Where an iteration moved the distance."""

    CONVERGING = "converging"
    NEUTRAL = "neutral"
    DIVERGING = "diverging"


_PARTS: Final = (
    "unverified_criteria",
    "failing_checks",
    "unresolved_blockers",
    "unrelated_changes",
)


@dataclass(frozen=True, slots=True)
class CddDistance:
    """D(R) as four parts; `None` is an unknown part, which is reported and never zero."""

    unverified_criteria: int | None
    failing_checks: int | None
    unresolved_blockers: int | None
    unrelated_changes: int | None

    def __post_init__(self) -> None:
        for name in _PARTS:
            value = getattr(self, name)
            if value is not None and value < 0:
                raise ValueError(f"{name} must be >= 0, got {value}")

    def _parts(self) -> tuple[int | None, ...]:
        return (
            self.unverified_criteria,
            self.failing_checks,
            self.unresolved_blockers,
            self.unrelated_changes,
        )

    @property
    def known_total(self) -> int:
        """The sum of the parts that are known."""
        return sum(part for part in self._parts() if part is not None)

    @property
    def unknowns(self) -> int:
        """How many parts are unknown."""
        return sum(part is None for part in self._parts())

    def to_payload(self) -> dict[str, int | None]:
        return dict(zip(_PARTS, self._parts(), strict=True))

    @classmethod
    def from_payload(cls, payload: Mapping[str, object]) -> Self | None:
        """A forward-compatible reader: unknown keys are ignored, and a payload that is not a
        distance (a part missing, not an int or null, a bool, or negative) is `None`, not an error."""
        parts: list[int | None] = []
        for name in _PARTS:
            if name not in payload:
                return None
            value = payload[name]
            if value is not None and (
                isinstance(value, bool) or not isinstance(value, int) or value < 0
            ):
                return None
            parts.append(value)
        return cls(*parts)


class TrajectoryClassifier:
    """Classifies how an iteration moved D(R). Stateless."""

    def classify(self, previous: CddDistance | None, current: CddDistance) -> Trajectory:
        # 1. Nothing to converge from: the first measurement gathers evidence.
        if previous is None:
            return Trajectory.NEUTRAL
        before, after = previous._parts(), current._parts()
        # 2. The iteration loses a previously established fact.
        if any(old is not None and new is None for old, new in zip(before, after, strict=True)):
            return Trajectory.DIVERGING
        # 3. Over the parts known in both, the distance moved.
        common = [(old, new) for old, new in zip(before, after, strict=True) if old is not None]
        delta = sum(new - old for old, new in common if new is not None)
        if delta < 0:
            return Trajectory.CONVERGING
        if delta > 0:
            return Trajectory.DIVERGING
        # 4. No movement, but a discovery step replaced an unknown.
        if any(old is None and new is not None for old, new in zip(before, after, strict=True)):
            return Trajectory.CONVERGING
        # 5. Nothing moved.
        return Trajectory.NEUTRAL


TRAJECTORIES: Final[TrajectoryClassifierInterface] = TrajectoryClassifier()
"""Stateless, so one instance serves every caller."""
