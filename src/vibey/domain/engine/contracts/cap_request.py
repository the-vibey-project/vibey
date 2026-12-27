# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from vibey.domain.engine.models.cap_field import CapField
from vibey.domain.engine.models.invalid_budget_change import InvalidBudgetChange


@dataclass(frozen=True, slots=True)
class CapRequest:
    """What a person asked for: caps to set to a value, and caps to clear.

    Built by `CapChangePlanner.setting` or `.clearing`, which refuse any value that is
    not a cap. The two sets never overlap: a cap is set or cleared, never both.
    """

    set_to: Mapping[CapField, float | int]
    clear: frozenset[CapField] = frozenset()

    def __post_init__(self) -> None:
        both = self.clear & self.set_to.keys()
        if both:
            names = ", ".join(sorted(cap.value for cap in both))
            raise InvalidBudgetChange(f"{names} cannot be both set and cleared")
        # A copy the caller cannot change after the check.
        object.__setattr__(self, "set_to", MappingProxyType(dict(self.set_to)))
