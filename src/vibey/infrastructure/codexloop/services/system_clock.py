# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Real Clock and Sleeper adapters. Test doubles live in tests/application/fakes.py."""

from __future__ import annotations

from datetime import UTC, datetime

from vibey.infrastructure.codexloop.services.interfaces.system_clock_interface import (
    SystemClockInterface,
)


class SystemClock(SystemClockInterface):
    def now(self) -> datetime:
        return datetime.now(UTC)
