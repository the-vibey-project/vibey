# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ResetSupport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class ResetSupportInterface(Protocol):
    @staticmethod
    def reset(ctx: Any, run_id: str | None = ..., label: str = ...) -> None:
        """Record a savepoint (commit if dirty, else ref-tag only)."""
        ...
