# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class CoverChangedCommandInterface(Protocol):
    """`cover-changed`: run the affected tests and report changed lines nothing covers."""

    def run(
        self,
        *,
        base: str,
        files: Sequence[str] | None,
        fmt: str,
        run_selection: bool = ...,
        data: Path | None = ...,
    ) -> int:
        """0 when every changed executable line and branch is covered, 1 when not, 2 when
        the check itself could not be made. `run_selection`: with no changed source line to
        judge, still run the selected tests and fail when they fail. `data`: run no tests, and
        judge the changed lines against that coverage file."""
        ...
