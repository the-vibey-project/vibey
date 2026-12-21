# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ConformanceWindow` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol, runtime_checkable


@runtime_checkable
class ConformanceWindowInterface(Protocol):
    @staticmethod
    def conformance_poll_seconds(environ: Mapping[str, str]) -> float | None:
        """The run-directory wait the operator declared, or `None` for the built-in default."""
        ...
