# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SurfaceCacheLaneConfig:
    """`[surfaces.cache]`: the in-process memo in front of the cache surface."""

    memo: bool = True
    memo_max_entries: int = 10_000
    memo_max_value_bytes: int = 65_536
