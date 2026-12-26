# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `qwenloop model bench` needs and offers: interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class ModelBenchCommandInterface(Protocol):
    def run(self, entry: str, *, turns: int, repo: Path, evidence_file: Path | None) -> None:
        """Bench the catalogue entry `entry` and print what it measured."""
        ...
