# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Self

from vibey.domain.engine.services.interfaces.cdd_distance_interface import CddDistanceInterface


@dataclass(frozen=True, slots=True)
class CddDistance(CddDistanceInterface):
    """D(R) as four parts; `None` is an unknown part, which is reported and never zero."""

    unverified_criteria: int | None
    failing_checks: int | None
    unresolved_blockers: int | None
    unrelated_changes: int | None

    def __post_init__(self) -> None:
        from vibey.domain.engine.services.cdd import Cdd

        for name in Cdd._PARTS:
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
        from vibey.domain.engine.services.cdd import Cdd

        return dict(zip(Cdd._PARTS, self._parts(), strict=True))

    @classmethod
    def from_payload(cls, payload: Mapping[str, object]) -> Self | None:
        """A forward-compatible reader: unknown keys are ignored, and a payload that is not a
        distance (a part missing, not an int or null, a bool, or negative) is `None`, not an error."""
        from vibey.domain.engine.services.cdd import Cdd

        parts: list[int | None] = []
        for name in Cdd._PARTS:
            if name not in payload:
                return None
            value = payload[name]
            if value is not None and (
                isinstance(value, bool) or not isinstance(value, int) or value < 0
            ):
                return None
            parts.append(value)
        return cls(*parts)
