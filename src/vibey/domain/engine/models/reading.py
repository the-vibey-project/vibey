# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
import math
from dataclasses import dataclass

from vibey.domain.engine.models.unrecognized_metric import StoredMetric


@dataclass(frozen=True, slots=True)
class Reading:
    """One measured value of one metric: finite and never negative."""

    metric: StoredMetric
    value: float

    def __post_init__(self) -> None:
        if isinstance(self.value, bool) or not isinstance(self.value, int | float):
            raise ValueError(f"a reading of {self.metric} must be a number")
        if not math.isfinite(self.value) or self.value < 0:
            raise ValueError(f"a reading of {self.metric} must be finite and not negative")
        object.__setattr__(self, "value", float(self.value))
