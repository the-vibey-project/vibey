# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import os
from collections.abc import Callable
from typing import TYPE_CHECKING

import typer

from vibey.cli.engine.services.interfaces.local_database_doctor_interface import (
    LocalDatabaseDoctorInterface,
)

if TYPE_CHECKING:
    from vibey.infrastructure.engine.repositories.interfaces.passwordless_reach_probe_interface import (
        PasswordlessReachProbeInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.database_check_interface import (
        DatabaseCheckInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.database_security_checks_interface import (
        DatabaseSecurityChecksInterface,
    )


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
        database: DatabaseCheckInterface | None = None,
        checks: Callable[[], DatabaseSecurityChecksInterface] | None = None,
        probe: Callable[[], PasswordlessReachProbeInterface] | None = None,
    ) -> None:
        self._database = database
        self._checks = checks
        self._probe = probe

    async def security_lines(self) -> tuple[list[str], bool]:
        from vibey.bootstrap.engine.services.bootstrap_support import BootstrapSupport
        from vibey.infrastructure.engine.services.database_check import DatabaseCheck
        from vibey.infrastructure.engine.services.database_security_checks import (
            DatabaseSecurityChecks,
        )

        dsn = os.environ.get("VIBEY_PG_URL", "").strip()
        if not dsn:
            return [f"UNKNOWN {'ledger-guard':<20} VIBEY_PG_URL is not set; nothing to check"], True
        database = self._database or DatabaseCheck()
        security = (self._checks or DatabaseSecurityChecks)()
        results = await database.run(dsn, BootstrapSupport.migrations_dir(), security=security)
        found = [check for check in results if check.name != "database"]
        if not found:
            return [f"FAIL {'ledger-guard':<20} {results[0].detail}"], False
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
        finding = await (self._probe or PasswordlessReachProbe)().probe(dsn)
        return [f"{finding.verdict.mark} {name:<20} {finding.detail}"], (
            finding.verdict is not ReachVerdict.FAIL
        )

    async def passwordless(self) -> bool:
        lines, ok = await self.passwordless_lines()
        for line in lines:
            typer.echo(line)
        return ok
