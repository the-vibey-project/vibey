# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Measured selection of the local direct and hybrid turn schedulers."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class DispatchBenchmarkResult:
    winner: str
    direct_turns_per_second: float
    hybrid_turns_per_second: float
    rabbitmq_turns_per_second: float | None
    samples: int
    concurrency: int
