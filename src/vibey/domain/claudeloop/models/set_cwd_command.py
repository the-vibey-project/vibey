# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SetCwdCommand:
    """Change working directory at the next turn boundary."""

    path: str

    def __post_init__(self) -> None:
        if not self.path.strip():
            raise ValueError("cwd path must not be blank")
