# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Reset` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class ResetInterface(Protocol):
    @staticmethod
    def reset(yes: bool = ...) -> None:
        """Delete `.claudeloop/` (runs, state, locks). Refuses if a run is live."""
        ...
