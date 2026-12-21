# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ImpactMapStore` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.services.interfaces.impact_map_interface import ImpactMapInterface


@runtime_checkable
class ImpactMapStoreInterface(Protocol):
    def load(self, path: Path) -> ImpactMapInterface: ...

    def write(self, impact: ImpactMapInterface, path: Path) -> None: ...

    def from_coverage(
        self, data_file: Path, *, root: Path, commit: str, dirty: bool, returncode: int
    ) -> ImpactMapInterface: ...
