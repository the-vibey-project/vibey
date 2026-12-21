# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `VmEngineLauncher` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class VmEngineLauncherInterface(Protocol):
    def name(self, run_id: str) -> str: ...

    async def wrap(
        self, argv: Sequence[str], *, run_id: str, worktree: Path, env: Mapping[str, str]
    ) -> list[str]: ...

    async def kill(self, run_id: str) -> None: ...

    async def orphans(self) -> list[str]:
        """Instances carrying the prefix that this launcher did not start: what a worker killed outright left behind. Another live worker's instances are in the list too."""
        ...

    async def reap_orphans(self) -> list[str]:
        """Destroy `orphans()`; the names confirmed gone. Never called by the worker itself: at its start it cannot tell a dead worker's instance from a live sibling's. Only when no other worker is running on this host."""
        ...

    async def close(self) -> None:
        """Destroy every run's VM and stop the gate. Never raises: it runs in the worker's shutdown, where housekeeping that failed must not fail the exit."""
        ...

    @classmethod
    async def close_all(cls) -> int: ...
