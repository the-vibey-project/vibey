# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.models.cluster_check import ClusterCheck


@runtime_checkable
class ClusterPreflightInterface(Protocol):
    """Every in-cluster wiring check, in the order ``doctor --cluster`` prints them."""

    async def run(
        self,
        *,
        dsn: str,
        workspace: Path,
        migrations_dir: Path,
        environ: Mapping[str, str],
        uid: int,
    ) -> tuple[ClusterCheck, ...]:
        """Run the sweep. The migrations check runs only when the database connected."""
        ...
