# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import StrEnum


class MeasurementSubject(StrEnum):
    """One kind of thing 8.g asks a loop to measure about itself."""

    ROUTE = "route"
    RUN = "run"
    REJECT = "reject"
    SWITCH = "switch"
    PROBE = "probe"
    DEAD_LETTER = "dead_letter"
