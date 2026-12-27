# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import StrEnum


class CapField(StrEnum):
    """A cap a project's config carries, named by the key it is stored under."""

    MAX_CYCLE_DOLLARS = "max_cycle_dollars"
    MAX_CYCLE_TURNS = "max_cycle_turns"
