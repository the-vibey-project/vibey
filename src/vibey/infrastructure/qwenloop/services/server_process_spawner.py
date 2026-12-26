# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Starts a managed model server as its own process group.

The engine context ships a spawner, but `qwenloop` may import only `runners`
(`[tool.vibey.layout.context_imports]`), so this context declares its own.
"""

import asyncio
from collections.abc import Sequence
from typing import IO

from vibey.infrastructure.qwenloop.services.interfaces.server_process_spawner_interface import (
    ServerProcessSpawnerInterface,
)


class ServerProcessSpawner(ServerProcessSpawnerInterface):
    async def spawn(self, argv: Sequence[str], *, log: IO[bytes]) -> int:
        process = await asyncio.create_subprocess_exec(
            *argv, stdout=log, stderr=log, start_new_session=True
        )
        return process.pid
