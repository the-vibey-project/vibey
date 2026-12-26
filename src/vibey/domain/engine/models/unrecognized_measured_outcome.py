# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from dataclasses import dataclass
from typing import ClassVar

from vibey.domain.engine.models.measured_outcome import MeasuredOutcome
from vibey.domain.engine.models.unrecognized_value import UnrecognizedValue

type StoredMeasuredOutcome = MeasuredOutcome | UnrecognizedMeasuredOutcome


@dataclass(frozen=True, slots=True)
class UnrecognizedMeasuredOutcome(UnrecognizedValue):
    """A stored outcome this vibey has no `MeasuredOutcome` member for (vibey#642)."""

    members: ClassVar[frozenset[str]] = frozenset(m.value for m in MeasuredOutcome)
