# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Whether the database `VIBEY_PG_URL` names accepts a connection (`vibey up`).

One connection opened and closed: no query, no schema read, no write. The reason a connection
failed is the exception's type and message, and the DSN is not part of it -- a driver message
that carried one would leak a password into a terminal or a log (the DSN is replaced by
`<dsn>` wherever it appears).

Declared by `interfaces/reachability_interface.py` (ADR-0016).
"""

import asyncio

import asyncpg


class PostgresReachability:
    """Opens and closes one connection."""

    def check(self, dsn: str, *, timeout: float) -> str | None:
        try:
            asyncio.run(self._connect(dsn, timeout))
        except Exception as exc:  # noqa: BLE001 - any failure to connect is the answer
            return f"{type(exc).__name__}: {str(exc).replace(dsn, '<dsn>')}".rstrip(": ")
        return None

    @staticmethod
    async def _connect(dsn: str, timeout: float) -> None:
        connection = await asyncpg.connect(dsn, timeout=timeout)
        await connection.close()
