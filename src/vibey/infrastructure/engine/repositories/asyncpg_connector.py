# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The production PostgreSQL connector: one asyncpg connection per call."""

from __future__ import annotations

import functools
from typing import Any

import asyncpg

from vibey.infrastructure.engine.repositories.interfaces.asyncpg_connector_interface import (
    AsyncpgConnectorInterface,
)


class AsyncpgConnector(AsyncpgConnectorInterface):
    """Stateless: every `connect` opens a fresh connection the caller must close."""

    async def connect(self, dsn: str) -> Any:
        return await asyncpg.connect(dsn)

    @classmethod
    @functools.cache
    def asyncpg_connector(cls) -> AsyncpgConnector:
        return AsyncpgConnector()
