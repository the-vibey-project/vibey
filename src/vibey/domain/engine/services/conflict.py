# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.domain.engine.services.interfaces.conflict_interface import ConflictInterface


@dataclass(frozen=True)
class Conflict(ConflictInterface):
    """A row two ends changed differently that its table's rule could not settle."""

    table: str
    key: str
    reason: str

    def describe(self) -> str:
        return f"{self.table} {self.key}: {self.reason}"
