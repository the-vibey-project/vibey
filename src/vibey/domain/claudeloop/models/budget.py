# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Budget guardrails for an unattended, potentially multi-hour/multi-day run."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Budget:
    max_turns: int | None = None
    max_dollars: float | None = None
    max_attempts: int | None = None

    def __post_init__(self) -> None:
        for name, value in (
            ("max_turns", self.max_turns),
            ("max_dollars", self.max_dollars),
            ("max_attempts", self.max_attempts),
        ):
            if value is not None and value <= 0:
                raise ValueError(f"{name} must be positive when set")
