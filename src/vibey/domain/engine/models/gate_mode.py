# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import StrEnum


class GateMode(StrEnum):
    STRICT = "strict"
    FULL_TRANSCRIPT = "full_transcript"
    HUMAN = "human"
    FORCED = "forced"
