# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ProgressWaitConfig:
    initial_seconds: float = 30.0
    factor: float = 2.0
    ceiling_seconds: float = 300.0

    def __post_init__(self) -> None:
        if self.initial_seconds <= 0:
            raise ValueError("initial_seconds must be positive")
        if self.factor < 1.0:
            raise ValueError("factor must be >= 1.0")
        if self.ceiling_seconds < self.initial_seconds:
            raise ValueError("ceiling_seconds must be >= initial_seconds")
