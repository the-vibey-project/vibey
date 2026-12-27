# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ConsoleProgressReporter` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from datetime import datetime
from typing import Protocol, runtime_checkable


@runtime_checkable
class ConsoleProgressReporterInterface(Protocol):
    def turn_sent(self, *, attempt: int) -> None: ...

    def waiting(self, *, reason: str, until: datetime) -> None: ...

    def finished(self, *, success: bool, reason: str) -> None: ...
