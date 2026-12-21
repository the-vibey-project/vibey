# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    pass


@runtime_checkable
class ImpactMapStoreInterface(Protocol):
    """Reads, validates and writes the map."""

    def load(self, path: Path) -> Any:
        """The map at `path`; raises `ImpactMapError` for anything short of a trusted one."""
        ...

    def write(self, impact: Any, path: Path) -> None:
        """Write the map atomically."""
        ...

    def from_coverage(
        self, data_file: Path, *, root: Path, commit: str, dirty: bool, returncode: int
    ) -> Any:
        """Fold a coverage data file recorded with `--cov-context=test` into a map."""
        ...
