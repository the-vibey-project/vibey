# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PromptDeferredCommand:
    """Apply at a natural break: after a Continue verdict, before the next send."""

    text: str

    def __post_init__(self) -> None:
        if not self.text.strip():
            raise ValueError("prompt text must not be blank")
