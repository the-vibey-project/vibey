# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `FileIngestCursor` offers; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class FileIngestCursorInterface(Protocol):
    def load(self, log: Path) -> tuple[int, str] | None: ...

    def save(self, log: Path, seq: int, digest: str) -> None: ...
