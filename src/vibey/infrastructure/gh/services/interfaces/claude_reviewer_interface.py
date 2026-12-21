# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ClaudeReviewer` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class ClaudeReviewerInterface(Protocol):
    @staticmethod
    def prompt(number: int, head: str, marker: str) -> str: ...

    def argv(self, number: int, head: str, marker: str = ...) -> list[str]: ...

    def launch(self, number: int, head: str, marker: str) -> tuple[int, str]: ...
