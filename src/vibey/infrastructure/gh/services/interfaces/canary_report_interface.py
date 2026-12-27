# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class CanaryReportInterface(Protocol):
    """The generated block a page shows the latest measurement in."""

    def block(self, entry: Mapping[str, Any] | None) -> str:
        """The block, both markers included, for `entry` -- or saying there is none."""
        ...

    def apply(self, text: str, block: str) -> str:
        """`text` with its block replaced; `ValueError` when it has no block to replace."""
        ...
