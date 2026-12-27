# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Seat:
    """One relief agent: how to start it, and how to know it could work here."""

    name: str
    launch: str
    # Empty means "assume healthy": the seat is engaged without a preflight.
    health: str = ""
