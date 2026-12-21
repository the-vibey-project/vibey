# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ModelDeclaration:
    name: str
    context_window: int

    def __post_init__(self) -> None:
        if self.context_window < 1:
            raise ValueError(
                f"ModelDeclaration.context_window must be at least 1, got {self.context_window}"
            )
