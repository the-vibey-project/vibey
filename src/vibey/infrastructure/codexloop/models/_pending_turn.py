# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class _PendingTurn:
    turn_id: str | None = None
    final_message: str | None = None
    completed: bool = False
    failed: bool = False
    error_code: str | None = None
    error_type: str | None = None
