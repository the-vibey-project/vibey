# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class RunCursorInterface(Protocol):
    """Where a run of one character class ends, for lookups that never move backwards."""

    @property
    def scanned(self) -> int:
        """How many characters of the text this cursor has examined so far."""
        ...

    def end(self, index: int) -> int:
        """The first index at or after `index` whose character is not in the class: `index`
        itself when that character is not in it, or `index` is the end of the text."""
        ...
