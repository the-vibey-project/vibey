# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `SlashCmd` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class SlashCmdInterface(Protocol):
    @staticmethod
    def slash_cmd(text: str = ..., run_id: str | None = ...) -> None:
        """Inject a validated slash command into an active loop session."""
        ...
