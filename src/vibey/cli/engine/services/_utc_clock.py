# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from datetime import UTC, datetime

from vibey.cli.engine.services.interfaces.utc_clock_interface import UtcClockInterface


class _UtcClock(UtcClockInterface):
    """The wall clock, in UTC; the one the driver's records are stamped with."""

    def now(self) -> datetime:
        return datetime.now(UTC)
