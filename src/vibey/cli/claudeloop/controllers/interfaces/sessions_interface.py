# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Sessions` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class SessionsInterface(Protocol):
    @staticmethod
    def sessions(ctx: Any, cwd: str | None = ...) -> None:
        """List known Claude Code sessions, read-only — never mutates or drives a session, just shows what's there."""
        ...
