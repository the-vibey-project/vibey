# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from datetime import datetime

import anyio

from vibey.infrastructure.claudeloop.services.interfaces.anyio_sleeper_interface import (
    AnyioSleeperInterface,
)
from vibey.infrastructure.claudeloop.services.system_clock import SystemClock


class AnyioSleeper(AnyioSleeperInterface):
    """Sleeps in real wall-clock time via anyio, so it works under both the
    asyncio and trio backends the CLI's async bridge may select."""

    def __init__(self, clock: SystemClock) -> None:
        self._clock = clock

    async def sleep_until(self, instant: datetime) -> None:
        delay = (instant - self._clock.now()).total_seconds()
        if delay > 0:
            await anyio.sleep(delay)
