# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `DirectStartReader` offers; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.cli.engine.models.direct_start import DirectStart


@runtime_checkable
class DirectStartReaderInterface(Protocol):
    def task(
        self,
        text: str,
        *,
        checks: Sequence[str],
        repo: Path,
        config: Mapping[str, object],
    ) -> DirectStart:
        """A task in words, built as one item."""
        ...

    def supplied(
        self,
        *,
        checks: Sequence[str],
        repo: Path,
        config: Mapping[str, object],
    ) -> DirectStart:
        """A reviewed spec the caller holds, built as one item."""
        ...

    def plan(self, path: Path, *, config: Mapping[str, object]) -> DirectStart:
        """A person's own work plan. Raises ValueError naming what is wrong with it."""
        ...
