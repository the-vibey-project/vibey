# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What a memo has done so far, for whoever measures it (sub-doctrine 8.g)."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class MemoStats:
    hits: int
    misses: int
    evictions: int
    size: int
