# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from enum import StrEnum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass


class ModeSource(StrEnum):
    """Why the resolved mode is what it is -- recorded with every overflow (10.f)."""

    DECLARED = "declared"
    MEASURED = "measured"
    FALLBACK = "fallback"
