# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.lane_state import LaneState


@runtime_checkable
class LaneReadinessInterface(Protocol):
    """Reads, never assumes, whether the sovereign lane can serve."""

    def assess(self) -> LaneState:
        """Serving only when every check read a positive answer; a check that could not be
        read is a reason the lane is not serving, never a pass."""
        ...
