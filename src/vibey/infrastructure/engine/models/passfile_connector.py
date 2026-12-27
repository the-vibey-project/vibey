# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from pathlib import Path

import asyncpg


class PassfileConnector:
    """`asyncpg.connect` that reads one password file, the one vibey just wrote. Declared by
    `PassfileConnectorInterface`."""

    def __init__(self, passfile: Path) -> None:
        self._passfile = passfile

    async def __call__(self, dsn: str) -> asyncpg.Connection:
        return await asyncpg.connect(dsn, passfile=str(self._passfile))
