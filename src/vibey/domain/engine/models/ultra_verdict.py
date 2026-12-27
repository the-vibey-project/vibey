# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import StrEnum


class UltraVerdict(StrEnum):
    """What the next ULTRA pass does."""

    CONTINUE = "continue"
    OPERATOR_STOP = "operator_stop"
    BUDGET_BRAKE = "budget_brake"
    NEEDS_CAP = "needs_cap"
