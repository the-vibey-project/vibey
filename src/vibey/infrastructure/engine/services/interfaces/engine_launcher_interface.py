# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.isolation_level import IsolationLevel


@runtime_checkable
class EngineLauncherInterface(Protocol):
    @property
    def level(self) -> IsolationLevel:
        """The isolation this launcher gives a run: `container` or `vm`, never `worktree`."""
        ...

    async def wrap(
        self, argv: Sequence[str], *, run_id: str, worktree: Path, env: Mapping[str, str]
    ) -> list[str]:
        """The `docker run` command that runs `argv` in a container. The docker client is
        started with `env` too, which is where a secret's value comes from (`-e NAME`)."""
        ...

    async def kill(self, run_id: str) -> None:
        """Remove the container of one run, if it is still there."""
        ...
