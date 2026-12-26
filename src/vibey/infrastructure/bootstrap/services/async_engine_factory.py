# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Async SQLAlchemy engines, built the way the family builds its synchronous ones."""

import re
from collections.abc import Callable
from typing import Any

from vibey.infrastructure.bootstrap.services.failclose import Failclose
from vibey.infrastructure.bootstrap.services.interfaces.async_engine_factory_interface import (
    AsyncEngineFactoryInterface,
)


class AsyncEngineFactory(AsyncEngineFactoryInterface):
    """Holds no state, so a caller builds one wherever it needs an engine."""

    def __init__(self, creator: Callable[..., Any] | None = None) -> None:
        self._creator = creator

    def url(self, dsn: str) -> str:
        for scheme in ("postgres://", "postgresql://"):
            if dsn.startswith(scheme):
                dsn = "postgresql+asyncpg://" + dsn.removeprefix(scheme)
        if dsn.startswith("postgresql+asyncpg://"):
            # SQLAlchemy hands the query to `asyncpg.connect` as keywords, and asyncpg takes
            # libpq's `sslmode` values under `ssl` there (only its own DSN parser knows the
            # other name).
            return re.sub(r"([?&])sslmode=", r"\1ssl=", dsn)
        return dsn

    def create(self, dsn: str, **options: Any) -> Any:
        creator = self._creator
        if creator is None:
            # Imported here, so that importing this module needs no SQLAlchemy.
            from sqlalchemy.ext.asyncio import create_async_engine

            creator = create_async_engine
        merged: dict[str, Any] = {"pool_pre_ping": True, **options}
        return creator(self.url(dsn), **merged)

    def from_env(self, *, dsn_env: str = "DATABASE_URL", **options: Any) -> Any:
        return self.create(Failclose.require_env(dsn_env), **options)
