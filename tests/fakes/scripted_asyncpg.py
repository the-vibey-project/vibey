# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""An asyncpg connection that answers from a script, for code that issues its own SQL."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any


class ScriptedPostgres:
    """Each call is answered by the first script key its SQL contains. An answer may be a
    value, an exception to raise, or a callable given the statement's arguments. A call no
    key matches answers nothing: None, or no rows for `fetch`."""

    def __init__(self, script: dict[str, Any] | None = None) -> None:
        self.script = dict(script or {})
        self.statements: list[tuple[str, tuple[Any, ...]]] = []
        self.closed = False

    @property
    def executed(self) -> list[str]:
        return [sql for sql, _ in self.statements]

    async def execute(self, sql: str, *args: Any) -> Any:
        return self._answer(sql, args)

    async def fetchval(self, sql: str, *args: Any) -> Any:
        return self._answer(sql, args)

    async def fetchrow(self, sql: str, *args: Any) -> Any:
        return self._answer(sql, args)

    async def fetch(self, sql: str, *args: Any) -> Any:
        answer = self._answer(sql, args)
        return [] if answer is None else answer

    @asynccontextmanager
    async def transaction(self) -> AsyncIterator[None]:
        yield

    async def close(self) -> None:
        self.closed = True

    def _answer(self, sql: str, args: tuple[Any, ...]) -> Any:
        self.statements.append((sql, args))
        for key, answer in self.script.items():
            if key in sql:
                if callable(answer):
                    answer = answer(*args)
                if isinstance(answer, BaseException):
                    raise answer
                return answer
        return None
