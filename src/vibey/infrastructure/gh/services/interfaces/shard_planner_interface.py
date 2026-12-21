# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol


class ShardPlannerInterface(Protocol):
    def parse(self, spec: str) -> tuple[int, int]: ...

    def select(self, weights: Mapping[str, int], index: int, count: int) -> frozenset[str]: ...
