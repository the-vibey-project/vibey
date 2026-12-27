# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from datetime import datetime
from typing import Protocol, runtime_checkable


@runtime_checkable
class UtcDayInterface(Protocol):
    def start(self, at: datetime) -> datetime:
        """Midnight UTC at the start of `at`'s day."""
        ...

    def label(self, at: datetime) -> str: ...
