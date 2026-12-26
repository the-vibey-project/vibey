# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A database version without a database (implements `DatabaseVersionReaderInterface`)."""

import asyncio


class ScriptedDatabaseVersionReader:
    def __init__(
        self,
        version: str = "17.2",
        *,
        fail: Exception | None = None,
        delay_seconds: float = 0.0,
    ) -> None:
        self._version = version
        self._fail = fail
        self._delay_seconds = delay_seconds
        self.dsns: list[str] = []

    async def version(self, dsn: str) -> str:
        self.dsns.append(dsn)
        await asyncio.sleep(self._delay_seconds)
        if self._fail is not None:
            raise self._fail
        return self._version
