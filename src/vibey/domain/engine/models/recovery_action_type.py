# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import StrEnum


class RecoveryActionType(StrEnum):
    ROLLBACK = "rollback"
    ROLL_FORWARD = "roll_forward"
    FALLBACK = "fallback"
