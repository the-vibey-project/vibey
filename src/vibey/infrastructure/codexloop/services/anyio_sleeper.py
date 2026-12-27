# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from datetime import datetime

import anyio

from vibey.application.runners.services.interfaces.clock_interface import ClockInterface
from vibey.infrastructure.codexloop.services.interfaces.anyio_sleeper_interface import (
    AnyioSleeperInterface,
)
from vibey.infrastructure.codexloop.services.system_clock import SystemClock


class AnyioSleeper(AnyioSleeperInterface):
    """Sleep the remaining delta via ``anyio.sleep``; past targets are a no-op."""

    def __init__(self, clock: ClockInterface | None = None) -> None:
        self._clock: ClockInterface = clock if clock is not None else SystemClock()

    async def sleep_until(self, when: datetime) -> None:
        delay = (when - self._clock.now()).total_seconds()
        if delay > 0:
            await anyio.sleep(delay)
