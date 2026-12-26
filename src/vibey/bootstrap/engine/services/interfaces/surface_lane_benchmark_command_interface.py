# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`scripts/bench_surface_lanes.py`, composed (#1020). Interfaces declare; they never consume."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol, runtime_checkable


@runtime_checkable
class SurfaceLaneBenchmarkCommandInterface(Protocol):
    def run(self, argv: Sequence[str]) -> int:
        """Measure, write the JSON and return the exit code."""
        ...
