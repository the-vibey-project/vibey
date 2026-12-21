# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SetModelCommand:
    """Change model (alias or raw id) at the next turn boundary."""

    model: str

    def __post_init__(self) -> None:
        if not self.model.strip():
            raise ValueError("model must not be blank")
