# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `UnwindSupport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class UnwindSupportInterface(Protocol):
    @staticmethod
    def unwind(ctx: Any, to: str = ..., run_id: str | None = ..., backup: bool = ...) -> None:
        """Hard-reset to a save point. Refuses while a run is live."""
        ...
