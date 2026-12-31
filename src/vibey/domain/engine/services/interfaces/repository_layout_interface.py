# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol, runtime_checkable


@runtime_checkable
class RepositoryLayoutInterface(Protocol):
    def describe(self, paths: Sequence[str], *, limit: int = ..., per_directory: int = ...) -> str:
        """The paths by directory, one line each, within `limit` characters; empty for none."""
        ...
