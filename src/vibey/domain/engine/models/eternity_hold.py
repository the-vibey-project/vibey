# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Why ETERNITY is not starting a lane now (#1178)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class EternityHold:
    # Stable word a log can compare between polls: rest, host or lane.
    cause: str
    detail: str
