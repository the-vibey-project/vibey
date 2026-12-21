# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from datetime import datetime
from typing import Protocol


class RestWindowInterface(Protocol):
    """One Sabbath: sundown Friday to sundown Saturday."""

    opened: datetime

    resumes: datetime

    computed: bool

    basis: str

    def contains(self, at: datetime) -> bool: ...

    def report(self) -> str:
        """One line for a log: what is held, under which rule, and until when."""
        ...

    def summary(self) -> str:
        """The same fact as markdown for a job summary: paused, not failed (10.f)."""
        ...
