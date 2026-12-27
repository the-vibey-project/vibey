# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.merge_outcome import MergeOutcome


@runtime_checkable
class StateMergerInterface(Protocol):
    """Merges two ends' snapshots against the one they last agreed on."""

    def merge(self, base: Any | None, mine: Any, theirs: Any | None) -> MergeOutcome: ...
