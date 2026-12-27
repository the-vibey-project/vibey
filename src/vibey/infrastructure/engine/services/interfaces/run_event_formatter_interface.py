# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `RunEventFormatter` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol, runtime_checkable


@runtime_checkable
class RunEventFormatterInterface(Protocol):
    def close(self) -> str:
        """The newline that ends an answer left open, when output moves to another stream."""
        ...

    def render(self, event: Mapping[str, object]) -> str: ...
