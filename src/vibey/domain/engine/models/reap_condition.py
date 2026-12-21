# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import StrEnum


class ReapCondition(StrEnum):
    """What was stuck. One member per measurable condition; see the module docstring."""

    HUNG_HANDLER = "hung_handler"
    HOLDER_GONE = "holder_gone"
    LEASE_EXPIRED = "lease_expired"
    POISON = "poison"
    STALE_READY = "stale_ready"
    DEAD_LETTERED = "dead_lettered"
