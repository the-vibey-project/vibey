# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import StrEnum


class ResearchOnUnavailable(StrEnum):
    """What a research job does when its provider can obtain no evidence."""

    GATE = "gate"
    RECORD_GAP = "record_gap"
