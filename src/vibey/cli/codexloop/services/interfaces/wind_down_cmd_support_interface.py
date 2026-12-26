# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `WindDownCmdSupport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class WindDownCmdSupportInterface(Protocol):
    @staticmethod
    def wind_down(ctx: Any, run_id: str | None = ..., reason: str | None = ...) -> None:
        """Request a graceful wind-down at the next control boundary."""
        ...
