# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `StreamRedactor` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class StreamRedactorInterface(Protocol):
    def feed(self, text: str) -> str:
        """Adds `text`; returns the part now safe to emit (possibly empty)."""
        ...

    def flush(self) -> str: ...
