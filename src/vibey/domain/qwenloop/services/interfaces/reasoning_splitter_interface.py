# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Keeps a reply's inline reasoning apart from its answer."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class ReasoningSplitterInterface(Protocol):
    def split(self, content: str) -> tuple[str, str | None]:
        """`content` as (answer, inline reasoning); None when it held none."""
        ...
