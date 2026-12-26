# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract of keeping a run's coverage data. Interfaces declare; they never consume."""

from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class CoverageDataKeeperInterface(Protocol):
    def keep(self, *, data_file: Path, keep_dir: Path) -> Path | None:
        """The kept copy's path, or None when there is no data."""
        ...

    def restore(self, *, kept: Path | None, cwd: Path) -> bool:
        """True when `<cwd>/.coverage` now holds the kept data."""
        ...
