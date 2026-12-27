# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Whether the database `VIBEY_PG_URL` names accepts a connection (`vibey up`).

One connection opened and closed, through the family's engine factory as every other connection
vibey makes: no statement of its own, no schema read, no write. The reason a connection
failed is the exception's type and message, and the DSN is not part of it -- a driver message
that carried one would leak a password into a terminal or a log (the DSN is replaced by
`<dsn>` wherever it appears).

Declared by `interfaces/reachability_interface.py` (ADR-0016).
"""

import asyncio
from urllib.parse import parse_qsl, unquote, urlsplit

from sqlalchemy.pool import NullPool

from vibey.infrastructure.bootstrap.services.async_engine_factory import AsyncEngineFactory
from vibey.infrastructure.bootstrap.services.interfaces.async_engine_factory_interface import (
    AsyncEngineFactoryInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_reachability_interface import (
    PostgresReachabilityInterface,
)


class PostgresReachability(PostgresReachabilityInterface):
    """Opens and closes one connection."""

    def __init__(self, engines: AsyncEngineFactoryInterface | None = None) -> None:
        self._engines = AsyncEngineFactory() if engines is None else engines

    def check(self, dsn: str, *, timeout: float) -> str | None:
        try:
            asyncio.run(self._connect(dsn, timeout))
        except Exception as exc:  # noqa: BLE001 - any failure to connect is the answer
            return f"{type(exc).__name__}: {self._redact(str(exc), dsn)}".rstrip(": ")
        return None

    @staticmethod
    def _redact(message: str, dsn: str) -> str:
        """`message` with the DSN, and each secret in it taken on its own, replaced.

        A driver may quote just the password, or the password percent-decoded, rather than the
        whole address, so each is replaced wherever it stands: the userinfo password, and the
        value of any query parameter whose name mentions a password or a key."""
        secrets: set[str] = set()
        try:
            parts = urlsplit(dsn)
            candidates = [
                parts.password or "",
                *(
                    value
                    for name, value in parse_qsl(parts.query)
                    if "pass" in name.lower() or "key" in name.lower()
                ),
            ]
        except ValueError:  # an address that will not parse has no secrets to find in it
            candidates = []
        for candidate in candidates:
            secrets.update({candidate, unquote(candidate)})
        redacted = message.replace(dsn, "<dsn>")
        for secret in sorted(filter(None, secrets), key=len, reverse=True):
            redacted = redacted.replace(secret, "<secret>")
        return redacted

    async def _connect(self, dsn: str, timeout: float) -> None:
        # NullPool: one connection, really closed, and nothing left behind for the next call.
        engine = self._engines.create(dsn, poolclass=NullPool, connect_args={"timeout": timeout})
        try:
            connection = await engine.connect()
            await connection.close()
        finally:
            await engine.dispose()
