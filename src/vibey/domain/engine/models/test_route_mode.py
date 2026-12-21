# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import StrEnum
from typing import Self


class TestRouteMode(StrEnum):
    """How a test command is routed (`VIBEY_HARNESS_ROUTE`)."""

    __test__ = False

    OFF = "off"
    LOCKED = "locked"
    QUEUE = "queue"

    @classmethod
    def parse(cls, text: str) -> Self:
        try:
            return cls(text.strip().lower())
        except ValueError:
            raise ValueError(
                f"vibey_harness_route must be one of off, locked, queue; got {text!r}"
            ) from None
