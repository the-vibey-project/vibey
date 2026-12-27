# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What a surface lane does about a failed operation."""

from __future__ import annotations

from enum import StrEnum


class FailureVerdict(StrEnum):
    """One verdict for one failure (ADR-0047 §8)."""

    RETRY = "retry"
    """Trying again cannot do the thing twice, and may well work."""
    OUTCOME_UNKNOWN = "outcome_unknown"
    """It may or may not have happened; a person decides."""
    PERMANENT = "permanent"
    """Trying again would fail the same way."""
    NOT_FOUND = "not_found"
    """Not a failure: the thing asked for is not there."""
