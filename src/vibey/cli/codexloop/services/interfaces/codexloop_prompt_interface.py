# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `CodexloopPrompt` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class CodexloopPromptInterface(Protocol):
    @staticmethod
    def prompt(
        ctx: Any, text: str = ..., now: bool = ..., next_turn: bool = ..., run_id: str | None = ...
    ) -> None:
        """Queue an operator prompt. Requires exactly one of --now / --next-turn."""
        ...
