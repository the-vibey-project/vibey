# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class HtmlSafeJsonInterface(Protocol):
    """Encodes a document for serving: deterministic, and inert inside HTML."""

    def dumps(self, document: object) -> str:
        """Sorted keys, ASCII only, `<`, `>` and `&` escaped, one trailing newline."""
        ...
