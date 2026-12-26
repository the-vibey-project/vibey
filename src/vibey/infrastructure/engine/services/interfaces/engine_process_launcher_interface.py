# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The environment, the spawn and the binary lookup of one engine's processes."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Protocol, TextIO, runtime_checkable

from vibey.infrastructure.engine.services.interfaces.spawned_process_interface import (
    SpawnedProcessInterface,
)


@runtime_checkable
class EngineProcessLauncherInterface(Protocol):
    def environment(self, session: Mapping[str, str] | None = None) -> dict[str, str]:
        """What every process of the engine starts with; a run's own overlay goes last."""
        ...

    async def spawn(
        self,
        *argv: str,
        stdout: int | TextIO,
        stderr: int | TextIO,
        cwd: Path | None = None,
        start_new_session: bool = False,
        session: Mapping[str, str] | None = None,
    ) -> SpawnedProcessInterface:
        """Start `argv` with `environment(session)`. There is no way to pass another one."""
        ...

    def resolve(self, argv: tuple[str, ...]) -> tuple[str, ...]:
        """`argv` with its program made absolute when it is on the PATH."""
        ...
