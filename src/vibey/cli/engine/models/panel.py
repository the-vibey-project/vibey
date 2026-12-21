# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.cli.engine.models.entry import Entry


@dataclass(frozen=True)
class Panel:
    """A titled group of the list, in the order its entries are meant to be read."""

    title: str
    entries: tuple[Entry, ...]
