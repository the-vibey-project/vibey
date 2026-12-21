# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The seams for resolving where this machine stands (sub-doctrine 8.i; vibey ADR-0016)."""

from __future__ import annotations

from typing import Protocol


class ResolvedLocationInterface(Protocol):
    """A place, its source, and how far it may be off (10.f)."""

    latitude: float

    longitude: float

    source: str

    accuracy_km: float

    coarse: bool

    def describe(self) -> str: ...
