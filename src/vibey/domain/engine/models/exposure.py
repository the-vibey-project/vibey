# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import StrEnum


class Exposure(StrEnum):
    """What a hub's bound address exposes, as `vibey doctor` reports it."""

    LOOPBACK = "loopback"
    DECLARED_LAN = "declared_lan"
    UNDECLARED = "undeclared"
