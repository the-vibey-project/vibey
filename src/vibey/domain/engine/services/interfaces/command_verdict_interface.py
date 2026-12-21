# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `CommandVerdict` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.blocked_match import BlockedMatch


@runtime_checkable
class CommandVerdictInterface(Protocol):
    def blocked_match(self) -> BlockedMatch | None:
        """The verdict as the original guard's `BlockedMatch`, or None when allowed."""
        ...
