# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from enum import StrEnum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass


class NotFound(StrEnum):
    """The exception a port raises when what was asked for is not there."""

    NONE = "none"
    KEY_ERROR = "KeyError"
    FILE_NOT_FOUND = "FileNotFoundError"
