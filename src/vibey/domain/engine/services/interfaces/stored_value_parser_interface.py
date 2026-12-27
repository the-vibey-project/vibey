# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class StoredValueParserInterface[M, U](Protocol):
    """Reads the stored text of one closed vocabulary."""

    def parse(self, raw: str) -> M | U:
        """The member, or the unrecognized text preserved. Never raises."""
        ...

    def known(self, raw: str) -> M | None:
        """The member, or None for a value this vibey does not know."""
        ...
