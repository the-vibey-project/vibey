# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import StrEnum


class VisualDecision(StrEnum):
    OPTED_IN = "opted_in"
    DECLINED = "declined"
    ACCEPTED = "accepted"
    WAIVED = "waived"
