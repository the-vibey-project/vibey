# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Watch` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class WatchInterface(Protocol):
    @staticmethod
    def watch(
        ctx: Any,
        run_id: str | None = ...,
        follow: bool = ...,
        stream: bool = ...,
        replay: bool = ...,
        speed: float = ...,
        cwd_dir: Path | None = ...,
    ) -> None:
        """Subscribe to run state-change publications, or attach a stream UI."""
        ...

    @staticmethod
    def sys_stdout_isatty() -> bool: ...
