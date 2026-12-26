# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""One measured turn of a bench."""

from collections.abc import Mapping
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class BenchTurn:
    turn: int
    wall_s: float
    input_tokens: int
    output_tokens: int
    timings: Mapping[str, float] | None
    tool_calls: int
