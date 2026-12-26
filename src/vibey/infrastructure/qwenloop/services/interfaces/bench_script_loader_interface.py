# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `BenchScriptLoader` offers: interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.qwenloop.models.bench_script import BenchScript


@runtime_checkable
class BenchScriptLoaderInterface(Protocol):
    def load(self, repo: Path) -> BenchScript:
        """The fixed session, built from the files in `repo`."""
        ...
