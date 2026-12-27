# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `SyncOutcome` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class SyncOutcomeInterface(Protocol):
    @staticmethod
    def discover(root: Path) -> list[Path]:
        """Every direct child of `root` that is a git work tree carrying .vibey-gh.toml."""
        ...

    @staticmethod
    def sync_repo(
        path: Path, protected: tuple[str, ...] = ..., check: bool = ...
    ) -> SyncOutcomeInterface:
        """One pass over one repository: push its current branch if it is safely green."""
        ...

    @staticmethod
    def run(
        paths: list[Path],
        interval: int = ...,
        once: bool = ...,
        protected: tuple[str, ...] = ...,
        check: bool = ...,
        report: Callable[[str], object] = ...,
        sleep: Callable[[float], object] = ...,
    ) -> None:
        """The loop. `once` makes a single pass — for tests, cron, and CI smoke."""
        ...
