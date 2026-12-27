# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `PermissionModeSupport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class PermissionModeSupportInterface(Protocol):
    @staticmethod
    def permission_mode(mode: str = ..., run_id: str | None = ...) -> None:
        """Queue a mid-run permission-mode change at the next turn boundary."""
        ...
