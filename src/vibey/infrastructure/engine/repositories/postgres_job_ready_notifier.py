# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""LISTEN/NOTIFY wakeup for job-ready events, with a timeout that doubles as
the 5-second poll fallback: a missed or coalesced notification costs
latency, never correctness, because the worker loop re-polls the queue on
every wakeup regardless of why it woke.

**The driver-level exemption.** LISTEN is the only persistence access in vibey that is not
SQLAlchemy Core or ORM: a notification arrives asynchronously, whenever the server sends
it, on the one session that subscribed, and SQLAlchemy has no API for receiving it. The
connection still comes from the family's engine factory, the notifier sends no SQL of its
own, and only `add_listener` and `remove_listener` are called on the driver connection
SQLAlchemy hands back. `import asyncpg` here names that connection's type."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from typing import cast
from uuid import UUID

import asyncpg
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine
from sqlalchemy.pool import NullPool

from vibey.infrastructure.bootstrap.services.async_engine_factory import AsyncEngineFactory
from vibey.infrastructure.bootstrap.services.interfaces.async_engine_factory_interface import (
    AsyncEngineFactoryInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_job_ready_notifier_interface import (
    PostgresJobReadyNotifierInterface,
)


class PostgresJobReadyNotifier(PostgresJobReadyNotifierInterface):
    _CHANNEL = "vibey_job_ready"

    _ANY = "*"

    def __init__(self, dsn: str, *, engines: AsyncEngineFactoryInterface | None = None) -> None:
        self._dsn = dsn
        self._engines = AsyncEngineFactory() if engines is None else engines
        self._engine: AsyncEngine | None = None
        self._conn: AsyncConnection | None = None
        self._listener: asyncpg.Connection | None = None
        self._waiters: dict[str, list[asyncio.Future[bool]]] = {}

    async def connect(self) -> None:
        # NullPool: this listener's one connection lives as long as the notifier does.
        self._engine = self._engines.create(self._dsn, poolclass=NullPool)
        self._conn = await self._engine.connect()
        raw = await self._conn.get_raw_connection()
        listener = cast("asyncpg.Connection", raw.driver_connection)
        self._listener = listener
        await listener.add_listener(PostgresJobReadyNotifier._CHANNEL, self._on_notify)

    async def close(self) -> None:
        if self._listener is not None and self._conn is not None and self._engine is not None:
            await self._listener.remove_listener(PostgresJobReadyNotifier._CHANNEL, self._on_notify)
            await self._conn.close()
            await self._engine.dispose()
            self._engine = self._conn = self._listener = None

    def _on_notify(self, connection: object, pid: int, channel: str, payload: str) -> None:
        for fut in (
            *self._waiters.pop(payload, []),
            *self._waiters.pop(PostgresJobReadyNotifier._ANY, []),
        ):
            if not fut.done():
                fut.set_result(True)

    async def wait_for_job_ready(self, project_id: UUID | None, *, timeout: timedelta) -> bool:
        loop = asyncio.get_running_loop()
        fut: asyncio.Future[bool] = loop.create_future()
        key = PostgresJobReadyNotifier._ANY if project_id is None else str(project_id)
        self._waiters.setdefault(key, []).append(fut)
        try:
            return await asyncio.wait_for(fut, timeout=timeout.total_seconds())
        except TimeoutError:
            return False
        finally:
            waiters = self._waiters.get(key)
            if waiters and fut in waiters:
                waiters.remove(fut)
                if not waiters:
                    del self._waiters[key]
