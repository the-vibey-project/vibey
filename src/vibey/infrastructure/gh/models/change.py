# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Change:
    """One announced line, its parts kept apart until they are rendered and escaped."""

    group: str
    word: str
    scope: str
    description: str
    reference: str = ""
    url: str = ""
    breaking: bool = False
