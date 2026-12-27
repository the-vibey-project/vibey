# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PromptNowCommand:
    """Replace the next turn's prompt immediately (at the next operator boundary)."""

    text: str

    def __post_init__(self) -> None:
        if not self.text.strip():
            raise ValueError("prompt text must not be blank")
