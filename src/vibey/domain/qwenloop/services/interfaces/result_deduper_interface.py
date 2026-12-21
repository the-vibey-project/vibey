# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ResultDeduper` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class ResultDeduperInterface(Protocol):
    def check(self, name: str, arguments: object, text: str, turn: int) -> str | None:
        """A short note when this call, made before, answered exactly the same; else None."""
        ...

    def note_call(self, name: str) -> None:
        """A call that can change files makes every earlier read stale."""
        ...
