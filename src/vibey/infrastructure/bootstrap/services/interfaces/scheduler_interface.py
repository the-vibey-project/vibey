# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Scheduler` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class SchedulerInterface(Protocol):
    @staticmethod
    def parse_cron_trigger(expr: str) -> Any:
        """Parse a 5- or 6-field NCRONTAB into a CronTrigger."""
        ...
