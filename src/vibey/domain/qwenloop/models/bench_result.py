# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A whole bench, with the method that produced it (10.f)."""

from dataclasses import dataclass

from vibey.domain.qwenloop.models.bench_turn import BenchTurn


@dataclass(frozen=True, slots=True)
class BenchResult:
    model: str
    backend: str
    method: str
    turns: tuple[BenchTurn, ...]
