# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.infrastructure.gh.services.interfaces.linear_fit_interface import LinearFitInterface


@dataclass(frozen=True)
class LinearFit(LinearFitInterface):
    """`y = intercept + slope * x`, with the basis it rests on and the samples behind it."""

    intercept: float
    slope: float
    n: int
    basis: str
    reason: str

    def at(self, x: float) -> float:
        """The line read at `x`. Meaningful only when `n > 0`; see `Prediction`."""
        return self.intercept + self.slope * x
