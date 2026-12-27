# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class TurnReplayerInterface(Protocol):
    """Replays corpus segments against a runner with a fixed number of workers."""

    def run(self, segments: Sequence[Any], workers: int) -> list[Any]:
        """One `TurnOutcome` per turn replayed."""
        ...
