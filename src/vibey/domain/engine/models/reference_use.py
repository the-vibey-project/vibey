# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import StrEnum


class ReferenceUse(StrEnum):
    """What a command does with a file it names."""

    EXECUTES = "executes"
    READS = "reads"
    CREATES = "creates"
