# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""ADR-0046 §11's deployment roles: what one loop-service process runs."""

from enum import StrEnum


class LoopServiceRole(StrEnum):
    ALL = "all"
    ROUTER = "router"
    SEAT = "seat"
