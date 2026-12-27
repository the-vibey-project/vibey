# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class RevisionReaderInterface(Protocol):
    """Reads the identity and commit time of the revision a paper is rendered from."""

    def read(self, revision: str = ...) -> tuple[str, str, int]:
        """The full SHA, its commit time as ISO-8601 UTC, and the same as Unix time."""
        ...
