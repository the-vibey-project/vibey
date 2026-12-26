# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A fit journal held in a list (#796)."""

from collections.abc import Mapping
from pathlib import Path
from typing import Any


class InMemoryFitJournal:
    """Implements `FitJournalInterface`, keeping every entry it is given."""

    def __init__(self, path: Path | None = None) -> None:
        self._path = path
        self.lines: list[dict[str, Any]] = []

    @property
    def path(self) -> Path | None:
        return self._path

    def append(self, entry: Mapping[str, object]) -> None:
        self.lines.append(dict(entry))

    def entries(self, kind: str, *, last: int | None = None) -> list[dict[str, Any]]:
        found = [dict(line) for line in self.lines if line.get("kind") == kind]
        if last is None:
            return found
        return found[-last:] if last > 0 else []
