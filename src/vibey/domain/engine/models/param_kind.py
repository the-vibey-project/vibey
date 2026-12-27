# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from enum import StrEnum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass


class ParamKind(StrEnum):
    """The wire type of one parameter."""

    STR = "str"
    OPTIONAL_STR = "optional_str"
    OPTIONAL_INT = "optional_int"
    BYTES = "bytes"
    MAPPING = "mapping"
