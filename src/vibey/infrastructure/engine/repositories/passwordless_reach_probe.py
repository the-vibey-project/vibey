# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import getpass
from collections.abc import Awaitable, Callable, Sequence
from typing import Any
from urllib.parse import parse_qs, urlsplit

import asyncpg

from vibey.infrastructure.engine.models.passwordless_reach import PasswordlessReach
from vibey.infrastructure.engine.models.passwordless_reach_finding import PasswordlessReachFinding
from vibey.infrastructure.engine.models.reach_verdict import ReachVerdict
from vibey.infrastructure.engine.repositories.interfaces.passwordless_reach_probe_interface import (
    PasswordlessReachProbeInterface,
)

type Connector = Callable[..., Awaitable[Any]]


class PasswordlessReachProbe(PasswordlessReachProbeInterface):
    """Tries the app DSN's database with an empty password. Declared by
    `interfaces/passwordless_reach_interface.py`."""

    __slots__ = ("_connect", "_os_user", "_socket_dirs", "_timeout")

    def __init__(
        self,
        *,
        connect: Connector = asyncpg.connect,
        socket_dirs: Sequence[str] = PasswordlessReach.DEFAULT_SOCKET_DIRS,
        os_user: str | None = None,
        timeout_seconds: float = 5.0,
    ) -> None:
        self._connect = connect
        self._socket_dirs = tuple(socket_dirs)
        self._os_user = getpass.getuser() if os_user is None else os_user
        self._timeout = timeout_seconds

    def endpoints(self, dsn: str) -> tuple[tuple[str, int], ...]:
        parts = urlsplit(dsn)
        port = parts.port or 5432
        host = parts.hostname or parse_qs(parts.query).get("host", [""])[0]
        found: list[tuple[str, int]] = []
        if host:
            found.append((host, port))
        if not host or host in PasswordlessReach._LOCAL_HOSTS or host.startswith("/"):
            found.extend((directory, port) for directory in self._socket_dirs)
        return tuple(dict.fromkeys(found))

    def roles(self, dsn: str) -> tuple[str, ...]:
        user = urlsplit(dsn).username
        return tuple(dict.fromkeys(role for role in (user, self._os_user) if role))

    def database(self, dsn: str) -> str:
        parts = urlsplit(dsn)
        return parts.path.lstrip("/") or parts.username or self._os_user

    async def probe(self, dsn: str) -> PasswordlessReachFinding:
        database = self.database(dsn)
        admitted: list[str] = []
        refused = 0
        for role in self.roles(dsn):
            for host, port in self.endpoints(dsn):
                outcome = await self._knock(host, port, role, database)
                if outcome is True:
                    admitted.append(f"{role} via {host}:{port}")
                elif outcome is False:
                    refused += 1
        if admitted:
            return PasswordlessReachFinding(
                ReachVerdict.FAIL,
                f"database {database!r} accepts a password-less login as "
                f"{', '.join(admitted)} (trust or peer authentication): any process "
                f"running as OS user {self._os_user!r} -- engine sessions included -- can "
                "open it without VIBEY_PG_URL; sub-doctrine 10.j requires scram-sha-256 "
                "for these connections (SECURITY.md §5, §7)",
            )
        if refused == 0:
            return PasswordlessReachFinding(
                ReachVerdict.UNKNOWN,
                f"could not reach the server to try a password-less login to {database!r}",
            )
        return PasswordlessReachFinding(
            ReachVerdict.PASS,
            f"{refused} password-less attempt(s) refused for {database!r} as "
            f"{', '.join(self.roles(dsn))}",
        )

    async def _knock(self, host: str, port: int, role: str, database: str) -> bool | None:
        """True if let in with an empty password, False if authentication refused it,
        None if it could not tell (unreachable, no such database, anything else)."""
        try:
            conn = await self._connect(
                host=host,
                port=port,
                user=role,
                database=database,
                # The point of the probe: an EMPTY password, which also keeps
                # PGPASSWORD and the passfile out of the attempt.
                password="",  # nosec B106
                timeout=self._timeout,
            )
        except (asyncpg.InvalidAuthorizationSpecificationError, asyncpg.InvalidPasswordError):
            return False
        except Exception:  # noqa: BLE001 - any other outcome says nothing about auth
            return None
        await conn.close()
        return True
