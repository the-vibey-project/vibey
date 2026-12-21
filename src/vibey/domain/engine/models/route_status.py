# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import StrEnum


class RouteStatus(StrEnum):
    ROUTED = "routed"
    UNROUTABLE = "unroutable"
    DEAD_LETTERED = "dead_lettered"
