# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import StrEnum


class RunStatus(StrEnum):
    EXITED = "exited"
    SUPERSEDED = "superseded"
    ABANDONED = "abandoned"
    REJECTED = "rejected"
    DEAD_LETTERED = "dead_lettered"
    DEADLINE_EXCEEDED = "deadline_exceeded"
    UNROUTABLE = "unroutable"
