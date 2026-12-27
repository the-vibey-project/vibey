# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from datetime import UTC, datetime

from vibey.bootstrap.engine.services.interfaces.system_clock_interface import SystemClockInterface


class SystemClock(SystemClockInterface):
    def now(self) -> datetime:
        return datetime.now(UTC)
