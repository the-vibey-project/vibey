# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `PromptSupport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class PromptSupportInterface(Protocol):
    @staticmethod
    def prompt(
        text: str = ...,
        now: bool = ...,
        at_break: bool = ...,
        run_id: str | None = ...,
        cwd_dir: Path | None = ...,
    ) -> None:
        """Inject a new prompt into an active loop session."""
        ...
