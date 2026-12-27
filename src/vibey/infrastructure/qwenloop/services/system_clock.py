# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The system clock behind the application's clock port."""

import time
from datetime import UTC, datetime

from vibey.infrastructure.qwenloop.services.interfaces.system_clock_interface import (
    SystemClockInterface,
)


class SystemClock(SystemClockInterface):
    def now(self) -> datetime:
        return datetime.now(UTC)

    def monotonic(self) -> float:
        return time.monotonic()
