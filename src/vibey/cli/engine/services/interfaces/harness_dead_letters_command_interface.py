# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract of `vibey test dead-letters`. Declares only."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class HarnessDeadLettersCommandInterface(Protocol):
    def run(
        self,
        *,
        as_json: bool,
        include_answered: bool,
        config: Path | None,
        environ: Mapping[str, str],
    ) -> int:
        """The dead letters, unanswered unless asked for all. 0, or 2 on a bad configuration."""
        ...
