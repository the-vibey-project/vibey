# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `EntryPointResolver` offers: interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Callable
from typing import Protocol, runtime_checkable


@runtime_checkable
class EntryPointResolverInterface(Protocol):
    def resolve(self, target: str) -> Callable[[], object]:
        """The callable `module:attribute` names."""
        ...
