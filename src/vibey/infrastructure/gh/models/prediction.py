# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Prediction:
    """What the estimator expects at `x`, and exactly what that expectation rests on."""

    value: float | None
    x: float
    basis: str
    n: int
    reason: str

    @property
    def known(self) -> bool:
        return self.value is not None
