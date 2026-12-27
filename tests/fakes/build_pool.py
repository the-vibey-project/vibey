# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""An asyncpg pool that answers `build_app`'s version check and nothing else."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager


class VersionOnlyConnection:
    async def fetchval(self, *_: object) -> str:
        return "170000"


class VersionOnlyPool:
    @asynccontextmanager
    async def acquire(self) -> AsyncIterator[VersionOnlyConnection]:
        yield VersionOnlyConnection()

    async def close(self) -> None:
        return None
