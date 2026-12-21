# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import StrEnum


class CddScope(StrEnum):
    """The scale at which D(R) is measured."""

    PROJECT = "project"
    PHASE = "phase"
    EPIC = "epic"
    ITEM = "item"
