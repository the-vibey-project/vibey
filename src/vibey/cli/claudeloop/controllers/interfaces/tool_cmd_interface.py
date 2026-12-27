# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ToolCmd` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class ToolCmdInterface(Protocol):
    @staticmethod
    def approve(request_id: str = ..., run_id: str | None = ...) -> None:
        """Approve a pending tool use."""
        ...

    @staticmethod
    def deny(request_id: str = ..., reason: str = ..., run_id: str | None = ...) -> None:
        """Deny a pending tool use."""
        ...
