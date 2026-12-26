# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The cache-read benchmark (#1020). Interfaces declare; they never consume."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol, runtime_checkable


@runtime_checkable
class SurfaceLaneBenchmarkInterface(Protocol):
    async def run(
        self,
        *,
        operations: int,
        warmup: int,
        concurrency: Sequence[int],
        modes: Sequence[str] = ...,
    ) -> dict[str, object]:
        """Time cache reads in each mode at each concurrency; the report is JSON-ready."""
        ...
