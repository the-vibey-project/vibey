# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Reproduction:
    """A declared command that reproduces a failure, or the reason there is none.

    A missing command is an answer, never a guess: `command` is None and `reason` says why.
    """

    command: str | None
    reason: str
