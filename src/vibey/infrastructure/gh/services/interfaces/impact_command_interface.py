# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class ImpactCommandInterface(Protocol):
    """`test-impact build` and `test-impact select`."""

    def build(self, *, extra_args: Sequence[str] = ..., from_data: Path | None = ...) -> int:
        """Run the suite once with contexts and write the map; 0 on success. With `from_data`,
        fold an existing coverage data file into the map and run nothing."""
        ...

    def select(self, *, base: str, fmt: str) -> int:
        """Print the selection for `base`; always 0, a doubt prints FULL."""
        ...
