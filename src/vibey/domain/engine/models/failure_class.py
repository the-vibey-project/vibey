# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import StrEnum


class FailureClass(StrEnum):
    CAPACITY = "capacity"  # opens the circuit
    ENGINE = "engine"  # opens after 3
    WORK = "work"  # the code is wrong -- circuit untouched
    VIBEY = "vibey"  # our bug -- circuit untouched
