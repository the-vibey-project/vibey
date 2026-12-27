# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from dataclasses import dataclass
from typing import ClassVar

from vibey.domain.engine.models.metric import Metric
from vibey.domain.engine.models.unrecognized_value import UnrecognizedValue

type StoredMetric = Metric | UnrecognizedMetric


@dataclass(frozen=True, slots=True)
class UnrecognizedMetric(UnrecognizedValue):
    """A stored metric this vibey has no `Metric` member for (vibey#642)."""

    members: ClassVar[frozenset[str]] = frozenset(m.value for m in Metric)
