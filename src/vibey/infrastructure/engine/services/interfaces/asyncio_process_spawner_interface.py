# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Starts an engine process."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Protocol, TextIO, runtime_checkable


@runtime_checkable
class AsyncioProcessSpawnerInterface(Protocol):
    async def spawn(
        self,
        argv: Sequence[str],
        *,
        env: Mapping[str, str],
        stdout: int | TextIO,
        stderr: int | TextIO,
        cwd: Path | None,
        start_new_session: bool,
    ) -> asyncio.subprocess.Process:
        """Start `argv` with exactly `env`, never the worker's own."""
        ...
