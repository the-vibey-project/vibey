# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Completion` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class CompletionInterface(Protocol):
    @staticmethod
    def with_done_marker_instruction(prompt_text: str, done_marker: str) -> str:
        """Ported from legacy/claude_autoresume.py's with_done_marker_instruction() as the fallback path for models without structured output."""
        ...
