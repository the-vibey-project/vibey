# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Unwind` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class UnwindInterface(Protocol):
    @staticmethod
    def unwind(
        ctx: Any,
        to: str = ...,
        run_id: str | None = ...,
        backup: bool = ...,
        cwd_dir: Path | None = ...,
    ) -> None:
        """Unwind the worktree to a prior save point (refuses while a run is active)."""
        ...
