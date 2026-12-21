# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import os
from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING

import typer

from vibey.cli.engine.services.interfaces.local_database_doctor_interface import (
    LocalDatabaseDoctorInterface,
)

if TYPE_CHECKING:
    import asyncpg

    from vibey.infrastructure.engine.models.cluster_check import ClusterCheck
    from vibey.infrastructure.engine.services.interfaces.database_security_checks_interface import (
        DatabaseSecurityChecksInterface,
    )

type Connect = Callable[[str], Awaitable[tuple[ClusterCheck, asyncpg.Connection | None]]]


class LocalDatabaseDoctor(LocalDatabaseDoctorInterface):
    """`vibey doctor`'s database sections, moved here from `cli/main.py`: the ledger guard and
    password-less access (ADR-0055), and the app DSN's database opened with no password at all
    (SECURITY.md §5, sub-doctrine 10.j). Each is printed as PASS, FAIL or UNKNOWN; an install
    with no `VIBEY_PG_URL` has nothing to check and is UNKNOWN, never PASS.

    Declared by `interfaces/doctor_probes_interface.py::LocalDatabaseDoctorInterface`. The
    database modules are imported when a check runs, as before, so `vibey`'s start-up does not
    load the database driver."""

    def __init__(
        self,
        *,
        connect: Connect | None = None,
        checks: Callable[[], DatabaseSecurityChecksInterface] | None = None,
    ) -> None:
        self._connect = connect
        self._checks = checks

    async def security_lines(self) -> tuple[list[str], bool]:
        from vibey.infrastructure.engine.services.cluster_preflight import ClusterPreflight
        from vibey.infrastructure.engine.services.database_security_checks import (
            DatabaseSecurityChecks,
        )

        dsn = os.environ.get("VIBEY_PG_URL", "").strip()
        if not dsn:
            return [f"UNKNOWN {'ledger-guard':<20} VIBEY_PG_URL is not set; nothing to check"], True
        connected, conn = await (self._connect or ClusterPreflight.check_database)(dsn)
        if conn is None:
            return [f"FAIL {'ledger-guard':<20} {connected.detail}"], False
        try:
            found = await (self._checks or DatabaseSecurityChecks)().run(conn, dsn)
        finally:
            await conn.close()
        return [f"{check.mark} {check.name:<20} {check.detail}" for check in found], all(
            check.ok for check in found
        )

    async def security(self) -> bool:
        lines, ok = await self.security_lines()
        for line in lines:
            typer.echo(line)
        return ok

    async def passwordless_lines(self) -> tuple[list[str], bool]:
        from vibey.infrastructure.engine.models.reach_verdict import ReachVerdict
        from vibey.infrastructure.engine.repositories.passwordless_reach_probe import (
            PasswordlessReachProbe,
        )

        name = "db-passwordless"
        dsn = os.environ.get("VIBEY_PG_URL", "").strip()
        if not dsn:
            return [f"UNKNOWN {name:<20} VIBEY_PG_URL is not set; nothing to check"], True
        finding = await PasswordlessReachProbe().probe(dsn)
        return [f"{finding.verdict.mark} {name:<20} {finding.detail}"], (
            finding.verdict is not ReachVerdict.FAIL
        )

    async def passwordless(self) -> bool:
        lines, ok = await self.passwordless_lines()
        for line in lines:
            typer.echo(line)
        return ok
