# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ResponseFeedbackCommand:
    """Record good/bad feedback on the last assistant response."""

    verdict: str  # good|bad
    note: str = ""

    def __post_init__(self) -> None:
        if self.verdict not in {"good", "bad"}:
            raise ValueError("verdict must be good or bad")
