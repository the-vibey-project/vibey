# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class CorpusSamplerInterface(Protocol):
    """Draws a stratified corpus of turn segments from a turn pool."""

    def sample(self, runs: Sequence[Any]) -> dict[str, Any]:
        """The corpus document: its segments, strata, allocation and provenance."""
        ...
