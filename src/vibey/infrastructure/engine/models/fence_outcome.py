# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import StrEnum


class FenceOutcome(StrEnum):
    """What a worktree fence decided (ADR-0046 §6)."""

    ACQUIRED = "acquired"
    SUPERSEDED = "superseded"
    BUSY = "busy"
    BUSY_SUPERSEDING = "busy_superseding"
