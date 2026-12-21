# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import StrEnum


class ReplyStatus(StrEnum):
    """How a lane answered. A reply claims no more than the operation did."""

    OK = "ok"
    NOT_FOUND = "not_found"
    ERROR = "error"
    REJECTED = "rejected"
    EXPIRED = "expired"
    PARKED = "parked"
