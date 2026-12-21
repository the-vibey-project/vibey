# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The production PostgreSQL connector: one asyncpg connection per call."""

from typing import Any, Final

import asyncpg

from vibey.infrastructure.engine.db.interfaces.connector_interface import PostgresConnectorInterface


class AsyncpgConnector:
    """Stateless: every `connect` opens a fresh connection the caller must close."""

    async def connect(self, dsn: str) -> Any:
        return await asyncpg.connect(dsn)


ASYNCPG_CONNECTOR: Final[PostgresConnectorInterface] = AsyncpgConnector()
