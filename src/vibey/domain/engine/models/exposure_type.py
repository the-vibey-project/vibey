# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import StrEnum


class ExposureType(StrEnum):
    REVISION = "revision"
    SLOT = "slot"
    CANARY = "canary"
    BLUE_GREEN = "blue_green"
    STAMP = "stamp"
