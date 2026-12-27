# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `EngineContainerLauncher` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class EngineContainerLauncherInterface(Protocol):
    @staticmethod
    def name(run_id: str) -> str: ...

    async def wrap(
        self, argv: Sequence[str], *, run_id: str, worktree: Path, env: Mapping[str, str]
    ) -> list[str]: ...

    async def kill(self, run_id: str) -> None: ...

    async def close(self) -> None:
        """Remove every run container this launcher started and its gate. Never raises: it runs in the worker's shutdown, where housekeeping that failed must not fail the exit."""
        ...

    async def reap_orphans(self) -> int:
        """Remove what workers that were killed outright left on this daemon."""
        ...

    @classmethod
    async def reap_all_orphans(cls) -> int:
        """`reap_orphans` once per runtime in use; the worker calls it as it starts."""
        ...

    @classmethod
    async def close_all(cls) -> int:
        """Close every launcher in this process; return how many. The worker calls this on its way out, beside `LoopProcessAdapter.end_active_sessions`: signalling the `docker run` client does not stop a container once the client is killed outright."""
        ...
