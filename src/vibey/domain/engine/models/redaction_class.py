# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import StrEnum


class RedactionClass(StrEnum):
    """Why a value was replaced."""

    SENSITIVE = "sensitive"
    PERSONAL = "personal"
    BYTES = "bytes"
