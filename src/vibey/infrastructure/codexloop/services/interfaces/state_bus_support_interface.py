# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `StateBusSupport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class StateBusSupportInterface(Protocol):
    @staticmethod
    def read_state(path: Path) -> dict[str, object]:
        """Return parsed state.json, or ``{}`` if missing/invalid. Never raises."""
        ...

    @staticmethod
    def watch_state(path: Path) -> dict[str, object]:
        """Alias for :func:`read_state` — one-shot snapshot for ``watch``."""
        ...
