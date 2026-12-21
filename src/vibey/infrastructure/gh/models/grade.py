# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Grade:
    """A prediction set beside the actual that later happened.

    `error` is `actual - predicted`: positive when the estimator under-predicted, which is
    the direction that misses deadlines and budgets. A prediction that had no value cannot
    be wrong, so its error is `None` and it is counted as ungraded rather than as a miss.
    """

    predicted: float | None
    actual: float
    basis: str
    n: int

    @property
    def error(self) -> float | None:
        return None if self.predicted is None else self.actual - self.predicted

    @property
    def abs_error(self) -> float | None:
        error = self.error
        return None if error is None else abs(error)

    @property
    def relative_error(self) -> float | None:
        """`error / actual`, or `None` when there is no error or nothing to divide by."""
        error = self.error
        if error is None or self.actual == 0:
            return None
        return error / self.actual
