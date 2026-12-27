# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The contract behind the source-shape gate (ADR-0117, ADR-0118, ADR-0119)."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class SourceShapeInterface(Protocol):
    """Reads `src/vibey` and says, in full, where it departs from the declared shape."""

    def violations(self) -> list[str]:
        """Every departure, as `CODE path: sentence`, sorted; empty when the tree conforms."""
        ...

    def counts(self) -> dict[str, int]:
        """The number of violations under each code."""
        ...

    def stray_files(self) -> list[str]:
        """Files under the root that are neither Python nor declared package data (ADR-0119)."""
        ...
