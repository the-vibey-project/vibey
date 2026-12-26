# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The production engine process spawner."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import TextIO

from vibey.infrastructure.engine.services.interfaces.asyncio_process_spawner_interface import (
    AsyncioProcessSpawnerInterface,
)
from vibey.infrastructure.engine.services.interfaces.spawned_process_interface import (
    SpawnedProcessInterface,
)


class AsyncioProcessSpawner(AsyncioProcessSpawnerInterface):
    async def spawn(
        self,
        argv: Sequence[str],
        *,
        env: Mapping[str, str],
        stdout: int | TextIO,
        stderr: int | TextIO,
        cwd: Path | None,
        start_new_session: bool,
    ) -> SpawnedProcessInterface:
        return await asyncio.create_subprocess_exec(
            *argv,
            stdout=stdout,
            stderr=stderr,
            cwd=cwd,
            env=env,
            start_new_session=start_new_session,
        )
