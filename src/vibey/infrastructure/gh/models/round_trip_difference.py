# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""One way a restored object differs from the record it came from (#1575)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class RoundTripDifference:
    forge_class: str
    source_id: str
    field: str
    expected: str
    found: str
