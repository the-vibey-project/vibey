# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `_Tree` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class TreeInterface(Protocol):
    def read(self, *parts: str) -> bytes | None: ...

    def names(self, *parts: str) -> tuple[str, ...]:
        """The entries of one directory, or none when it does not exist. A link on the way is refused, like everywhere else in this tree."""
        ...

    def write(self, data: bytes, *parts: str) -> None: ...
