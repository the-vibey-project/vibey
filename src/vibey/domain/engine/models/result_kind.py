# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from enum import StrEnum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass


class ResultKind(StrEnum):
    """The wire type of what an operation answers."""

    NONE = "none"
    STR = "str"
    OPTIONAL_STR = "optional_str"
    BYTES = "bytes"
    MAPPING = "mapping"
