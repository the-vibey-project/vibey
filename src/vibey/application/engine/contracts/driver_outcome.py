# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.services.failover_status import FailoverStatus


@dataclass(frozen=True, slots=True)
class DriverOutcome:
    """What happened, in one word, and the evidence behind it."""

    result: str
    detail: str = ""
    brief_path: str | None = None
    status: FailoverStatus | None = None
