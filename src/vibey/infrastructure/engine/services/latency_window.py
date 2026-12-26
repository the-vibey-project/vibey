# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""One operation's calls in one period, in bounded memory (#664): a process may never
collect (the hub runs no ticker), so only a uniform sample of the latencies is kept."""

from __future__ import annotations

from collections.abc import Callable

from vibey.infrastructure.engine.services.interfaces.latency_window_interface import (
    LatencyWindowInterface,
)


class LatencyWindow(LatencyWindowInterface):
    """Exact calls, errors and slowest; up to `limit` latencies, each call equally likely
    to be among them (reservoir sampling), for the percentiles."""

    def __init__(self, *, limit: int, randbelow: Callable[[int], int]) -> None:
        self._limit = limit
        self._randbelow = randbelow
        self._samples: list[float] = []
        self._calls = 0
        self._errors = 0
        self._slowest = 0.0

    @property
    def samples(self) -> tuple[float, ...]:
        return tuple(self._samples)

    @property
    def calls(self) -> int:
        return self._calls

    @property
    def errors(self) -> int:
        return self._errors

    @property
    def slowest(self) -> float:
        return self._slowest

    def add(self, seconds: float, *, failed: bool) -> None:
        self._calls += 1
        self._errors += failed
        self._slowest = max(self._slowest, seconds)
        if len(self._samples) < self._limit:
            self._samples.append(seconds)
            return
        drawn = self._randbelow(self._calls)
        if drawn < self._limit:
            self._samples[drawn] = seconds
