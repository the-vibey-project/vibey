# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A clock a test can move (implements `ClockInterface`)."""

from datetime import UTC, datetime, timedelta


class FakeClock:
    """Stands still until told otherwise, and never runs backwards."""

    def __init__(self, start: datetime = datetime(2026, 1, 1, tzinfo=UTC)) -> None:
        self._now = self._aware(start)

    def now(self) -> datetime:
        return self._now

    def advance(self, delta: timedelta) -> datetime:
        self.set(self._now + delta)
        return self._now

    def set(self, instant: datetime) -> None:
        if self._aware(instant) < self._now:
            raise ValueError("a clock does not run backwards")
        self._now = instant

    @staticmethod
    def _aware(instant: datetime) -> datetime:
        if instant.utcoffset() is None:
            raise ValueError("a clock reads instants with a timezone")
        return instant


class FakeMonotonicClock:
    """A monotonic clock a test moves by hand; `sleep` records and advances it."""

    def __init__(self) -> None:
        self.now = 0.0
        self.slept: list[float] = []

    def __call__(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.slept.append(seconds)
        self.now += seconds
