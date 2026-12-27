# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A surface operation's waiting and service times, computed one way everywhere."""

from __future__ import annotations

from datetime import datetime

from vibey.infrastructure.engine.services.interfaces.elapsed_milliseconds_interface import (
    ElapsedMillisecondsInterface,
)


class ElapsedMilliseconds(ElapsedMillisecondsInterface):
    def between(self, start: datetime | None, end: datetime | None) -> int | None:
        if start is None or end is None:
            return None
        return round((end - start).total_seconds() * 1000)
