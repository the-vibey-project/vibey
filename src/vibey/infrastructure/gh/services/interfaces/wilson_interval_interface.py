# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class WilsonIntervalInterface(Protocol):
    """The Wilson score interval of a binomial proportion."""

    def bounds(self, k: int, n: int, z: float) -> tuple[float, float] | None:
        """`(low, high)` for `k` of `n`, or None when `n` is 0: nothing was measured."""
        ...

    def confidence(self, z: float) -> float:
        """The two-sided confidence `z` stands for: 0.95 for 1.96."""
        ...
