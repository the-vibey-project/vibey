# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `RecordChecker` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class RecordCheckerInterface(Protocol):
    def check(self, line: bytes, previous: str | None) -> tuple[dict[str, Any] | None, str]:
        """The record and an empty string if `line` is sound, else None and why it is not."""
        ...

    def kind(self, line: bytes, previous: str | None) -> str | None:
        """The member of `BREAK_KINDS` that names what is wrong with `line`, or None."""
        ...
