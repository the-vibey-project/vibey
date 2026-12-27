# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Logs` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class LogsInterface(Protocol):
    @staticmethod
    def logs(
        run_id: str | None = ...,
        follow: bool = ...,
        chatter: bool = ...,
        cwd_dir: Path | None = ...,
    ) -> None:
        """Tail the per-run events.jsonl stream (redacted, realtime)."""
        ...
