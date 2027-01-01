# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""An idle-sleep assertion held while a job is leased.

A Mac that sleeps mid-job keeps the lease and says nothing for hours. `caffeinate -i`
holds off idle sleep; `-w` ends it with this process, so a killed worker leaves nothing
behind. It cannot stop a lid-closed sleep on battery."""

from __future__ import annotations

import asyncio
import os
import shutil
import sys
from collections.abc import AsyncIterator, Awaitable, Callable, Mapping
from contextlib import asynccontextmanager, suppress

from vibey.infrastructure.engine.services.interfaces.host_wake_lock_interface import (
    HostWakeLockInterface,
)


class HostWakeLock(HostWakeLockInterface):
    def __init__(
        self,
        *,
        platform: str = sys.platform,
        environ: Mapping[str, str] | None = None,
        which: Callable[[str], str | None] = shutil.which,
        spawn: Callable[
            ..., Awaitable[asyncio.subprocess.Process]
        ] = asyncio.create_subprocess_exec,
    ) -> None:
        self._platform = platform
        self._environ = os.environ if environ is None else environ
        self._which = which
        self._spawn = spawn

    @asynccontextmanager
    async def held(self) -> AsyncIterator[None]:
        holder = await self._start()
        try:
            yield
        finally:
            if holder is not None:
                with suppress(ProcessLookupError):
                    holder.terminate()
                await holder.wait()

    async def _start(self) -> asyncio.subprocess.Process | None:
        if self._platform != "darwin" or self._environ.get("VIBEY_KEEP_AWAKE") == "0":
            return None
        program = self._which("caffeinate")
        if program is None:
            return None
        with suppress(OSError):
            return await self._spawn(
                program,
                "-i",
                "-w",
                str(os.getpid()),
                stdin=asyncio.subprocess.DEVNULL,
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.DEVNULL,
            )
        return None
