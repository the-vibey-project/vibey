# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class LedgerSiteCommandInterface(Protocol):
    """Builds the static site from a shard file, with no database."""

    def run(self, source: Path, out: Path, *, json_only: bool) -> None:
        """A usage error without `json_only`; exit 1 for a file that is not a shard."""
        ...
