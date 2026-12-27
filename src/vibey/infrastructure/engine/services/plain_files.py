# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from pathlib import Path
from typing import BinaryIO, TextIO

from vibey.infrastructure.engine.services.interfaces.plain_files_interface import (
    PlainFilesInterface,
)


class PlainFiles(PlainFilesInterface):
    """The same operations over ordinary paths. Declared by `WorktreeFilesInterface`."""

    def read_text(self, path: Path, *, errors: str = "strict") -> str | None:
        return path.read_text(encoding="utf-8", errors=errors) if path.exists() else None

    def open_read(self, path: Path) -> BinaryIO | None:
        return path.open("rb") if path.exists() else None

    def size(self, path: Path) -> int | None:
        return path.stat().st_size if path.exists() else None

    def write_text(self, path: Path, text: str, *, exclusive: bool = False) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("x" if exclusive else "w", encoding="utf-8") as handle:
            handle.write(text)

    def open_write(self, path: Path) -> TextIO:
        path.parent.mkdir(parents=True, exist_ok=True)
        return path.open("w", encoding="utf-8")
