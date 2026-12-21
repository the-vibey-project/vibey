# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Real Clock and Sleeper adapters. FakeClock/FakeSleeper for tests live in
tests/application/fakes.py — never here, so production code never imports
test doubles."""

from __future__ import annotations

from datetime import UTC, datetime

from vibey.infrastructure.claudeloop.services.interfaces.system_clock_interface import (
    SystemClockInterface,
)


class SystemClock(SystemClockInterface):
    def now(self) -> datetime:
        return datetime.now(UTC)
