# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ContainedFiles` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import BinaryIO, Protocol, TextIO, runtime_checkable


@runtime_checkable
class ContainedFilesInterface(Protocol):
    def read_text(self, path: Path, *, errors: str = ...) -> str | None: ...

    def open_read(self, path: Path) -> BinaryIO | None: ...

    def size(self, path: Path) -> int | None: ...

    def write_text(self, path: Path, text: str, *, exclusive: bool = ...) -> None: ...

    def open_write(self, path: Path) -> TextIO: ...
