# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class CanaryLedgerInterface(Protocol):
    """The append-only, digest-chained record of every measurement."""

    def read(self, path: Path) -> tuple[Mapping[str, Any], ...]:
        """Every measurement's payload, oldest first; `ValueError` for a broken chain."""
        ...

    def append(self, path: Path, payload: Mapping[str, Any]) -> Mapping[str, Any]:
        """Append one measurement after the last, chained to it, and return its envelope."""
        ...
