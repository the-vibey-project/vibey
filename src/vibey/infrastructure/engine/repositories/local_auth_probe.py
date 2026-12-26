# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import re
from collections.abc import Awaitable, Callable, Sequence
from typing import Any
from urllib.parse import parse_qs, unquote, urlsplit

import asyncpg

from vibey.infrastructure.engine.models.auth_verdict import AuthVerdict
from vibey.infrastructure.engine.models.local_auth import LocalAuth
from vibey.infrastructure.engine.models.local_auth_finding import LocalAuthFinding
from vibey.infrastructure.engine.repositories.interfaces.local_auth_probe_interface import (
    LocalAuthProbeInterface,
)
from vibey.infrastructure.engine.repositories.ledger_guard_inspector import OwnedConnection

type Connector = Callable[..., Awaitable[Any]]


class LocalAuthProbe(LocalAuthProbeInterface):
    """Attempts password-less connections as the privileged roles; reads pg_hba."""

    def __init__(
        self,
        *,
        connect: Connector = asyncpg.connect,
        socket_dirs: Sequence[str] = LocalAuth.DEFAULT_SOCKET_DIRS,
        timeout_seconds: float = 5.0,
    ) -> None:
        self._connect = connect
        self._socket_dirs = tuple(socket_dirs)
        self._timeout = timeout_seconds

    def endpoints(self, app_url: str) -> tuple[tuple[str, int], ...]:
        """Where to knock: the DSN's own host, plus the local sockets when it is local.

        The host is read raw and URL-unquoted -- `%2Ftmp` is the socket directory
        `/tmp`, which `urlsplit().hostname` would lower-case and leave encoded -- and a
        libpq `?host=` parameter counts too."""
        parts = urlsplit(app_url)
        port = parts.port or 5432
        hostport = parts.netloc.rsplit("@", 1)[-1]
        if hostport.startswith("["):
            raw = hostport[1 : hostport.index("]")]
        else:
            raw = hostport.split(":", 1)[0]
        host = unquote(raw) or next(iter(parse_qs(parts.query).get("host", [])), "")
        found: list[tuple[str, int]] = []
        if host:
            found.append((host, port))
        if not host or host in LocalAuth._LOCAL_HOSTS or host.startswith("/"):
            found.extend((directory, port) for directory in self._socket_dirs)
        return tuple(dict.fromkeys(found))

    async def probe(self, app: OwnedConnection, app_url: str) -> LocalAuthFinding:
        roles = [str(r["rolname"]) for r in await app.fetch(LocalAuth._PRIVILEGED_ROLES)]
        database = str(await app.fetchval("SELECT current_database()"))
        admitted: list[str] = []
        refused = 0
        for role in roles:
            for host, port in self.endpoints(app_url):
                outcome = await self._knock(host, port, role, database)
                if outcome is True:
                    admitted.append(f"{role} via {host}:{port}")
                elif outcome is False:
                    refused += 1
        rules, undecidable = await self._non_scram_rules(app, roles)
        encryption = str(await app.fetchval(LocalAuth._ENCRYPTION))
        passwordless = [
            line for line, method in rules or () if method in LocalAuth.PASSWORDLESS_METHODS
        ]
        weak = [line for line, method in rules or () if method in LocalAuth.WEAK_PASSWORD_METHODS]
        if admitted or passwordless or weak or encryption != LocalAuth.REQUIRED_METHOD:
            parts = []
            if admitted:
                parts.append("accepted a password-less connection as " + ", ".join(admitted))
            if passwordless:
                parts.append(
                    "pg_hba.conf lets these in without a password: " + "; ".join(passwordless)
                )
            if weak:
                parts.append("pg_hba.conf lets these in without scram-sha-256: " + "; ".join(weak))
            if encryption != LocalAuth.REQUIRED_METHOD:
                parts.append(
                    f"password_encryption is {encryption!r}, so a password set now cannot be "
                    "proven by scram-sha-256"
                )
            return LocalAuthFinding(
                AuthVerdict.FAIL,
                " and ".join(parts)
                + " -- sub-doctrine 10.j requires scram-sha-256 for every connection; "
                "set the pg_hba.conf lines in SECURITY.md §7",
            )
        if rules is None or refused == 0 or undecidable:
            why = []
            if refused == 0:
                why.append("no password-less attempt could reach the server")
            if rules is None:
                why.append("pg_hba_file_rules is not readable by this role")
            if undecidable:
                why.append("these rules name users in a file: " + "; ".join(undecidable))
            return LocalAuthFinding(
                AuthVerdict.UNKNOWN,
                f"could not confirm that {', '.join(roles) or 'the owner'} need a password: "
                + "; ".join(why),
            )
        return LocalAuthFinding(
            AuthVerdict.PASS,
            f"{', '.join(roles)} refused without a password on {refused} attempt(s); "
            "pg_hba.conf has no rule that lets them in without scram-sha-256, and "
            "passwords are stored as SCRAM verifiers",
        )

    async def _knock(self, host: str, port: int, role: str, database: str) -> bool | None:
        """True if let in with an empty password, False if refused, None if unreachable."""
        try:
            conn = await self._connect(
                host=host,
                port=port,
                user=role,
                database=database,
                password="",  # nosec B106 - the probe IS an empty-password attempt
                timeout=self._timeout,
            )
        except (asyncpg.InvalidAuthorizationSpecificationError, asyncpg.InvalidPasswordError):
            return False
        except asyncpg.PostgresError:
            # The server answered but not with a session (no such database, too many
            # connections): not proof either way that a password is required.
            return None
        except (OSError, TimeoutError, asyncpg.InterfaceError):
            return None
        await conn.close()
        return True

    async def _non_scram_rules(
        self, app: OwnedConnection, roles: Sequence[str]
    ) -> tuple[list[tuple[str, str]] | None, list[str]]:
        """((rule, method) pairs that let one of `roles` in without scram-sha-256, rules
        that cannot be decided) -- (None, []) when pg_hba_file_rules is not readable."""
        try:
            rows = await app.fetch(
                LocalAuth._HBA, [*LocalAuth.PASSWORDLESS_METHODS, *LocalAuth.WEAK_PASSWORD_METHODS]
            )
        except asyncpg.InsufficientPrivilegeError:
            return None, []
        matching: list[tuple[str, str]] = []
        undecidable: list[str] = []
        for row in rows:
            users = list(row["user_name"] or [])
            line = (
                f"line {row['line_number']}: {row['type']} {','.join(row['database'] or [])} "
                f"{','.join(users)} {row['auth_method']}"
            )
            verdicts = [await self._matches(app, spec, roles) for spec in users]
            if True in verdicts:
                matching.append((line, str(row["auth_method"])))
            elif None in verdicts:
                undecidable.append(line)
        return matching, undecidable

    @staticmethod
    async def _matches(app: OwnedConnection, spec: str, roles: Sequence[str]) -> bool | None:
        """Whether a pg_hba user spec can match one of `roles`: `all`, a name, `+group`
        (membership), `/regex`, or `@file` (None: the file is not readable from here)."""
        if spec == "all":
            return True
        if spec.startswith("@"):
            return None
        if spec.startswith("+"):
            for role in roles:
                if await app.fetchval(LocalAuth._MEMBER_OF, role, spec[1:]):
                    return True
            return False
        if spec.startswith("/"):
            pattern = re.compile(spec[1:])
            return any(pattern.search(role) for role in roles)
        return spec in roles
