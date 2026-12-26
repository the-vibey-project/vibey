# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract for replacing a file whole. Interfaces declare; they never consume."""

from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class AtomicFileInterface(Protocol):
    def write(self, path: Path, data: bytes) -> None:
        """Put `data` at `path` so that no reader ever sees part of it."""
        ...
