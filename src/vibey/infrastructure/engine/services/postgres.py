# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import re
import subprocess  # nosec B404 - fixed argv, never shell=True
from collections.abc import Callable
from typing import TYPE_CHECKING, Final

from vibey.infrastructure.engine.models.postgres_command_result import PostgresCommandResult
from vibey.infrastructure.engine.services.interfaces.postgres_interface import PostgresInterface
from vibey.infrastructure.engine.services.interfaces.sync_command_runner_interface import (
    SyncCommandRunnerInterface,
)
from vibey.infrastructure.engine.services.sync_command_runner import (
    SyncCommandRunner,
)

if TYPE_CHECKING:
    from vibey.infrastructure.engine.models.postgres_version import PostgresVersion


class Postgres(PostgresInterface):
    """Local PostgreSQL discovery and opt-in installation.

    The conductor still accepts an explicit ``VIBEY_PG_URL`` for every database
    operation.  This module only removes the separate prerequisite of having a
    local server installed and started: ``doctor`` reports the local service, and
    ``doctor --install-postgres`` / ``install --postgres`` may install it.

    The application uses SQL features available in PostgreSQL 14 and later.  The
    upper bound is deliberately not a runtime restriction: a future major is
    accepted once it exists.  ``POSTGRES_SUPPORTED_MAJORS`` is the finite set of
    released majors that CI exercises today.  Where the local installer can choose
    a major (Homebrew) it installs ``POSTGRES_INSTALL_MAJOR``; Linux package
    managers install the distribution's own.
    """

    POSTGRES_MIN_MAJOR: Final = 14

    POSTGRES_LATEST_MAJOR: Final = 18

    POSTGRES_SUPPORTED_MAJORS: Final[tuple[int, ...]] = tuple(
        range(POSTGRES_MIN_MAJOR, POSTGRES_LATEST_MAJOR + 1)
    )

    # The major the chart (deploy/helm/vibey/values.yaml:53) and the CI gates run.
    POSTGRES_INSTALL_MAJOR: Final = 17

    POSTGRES_LOCAL_PORT: Final = 5432

    SCRAM_REQUIRED_NOTE: Final = (
        "before first use, give each role a password and set the scram-sha-256 "
        "pg_hba.conf lines in SECURITY.md §7 (sub-doctrine 10.j); `vibey doctor` fails "
        "local-auth and db-passwordless until they are set"
    )

    _VERSION_PATTERN = re.compile(r"\bPostgreSQL\)?\s+(\d+)(?:\.(\d+))?\b", re.IGNORECASE)

    _COMMAND_TIMEOUT_SECONDS: Final = 120.0

    CommandRunner = Callable[[tuple[str, ...]], PostgresCommandResult]

    Which = Callable[[str], str | None]

    @staticmethod
    def parse_postgres_version(text: str) -> PostgresVersion | None:
        """Parse ``psql``/``pg_config`` output without depending on its suffix."""
        from vibey.infrastructure.engine.models.postgres_version import PostgresVersion

        match = Postgres._VERSION_PATTERN.search(text)
        if match is None:
            return None
        return PostgresVersion(int(match.group(1)), int(match.group(2) or 0))

    @staticmethod
    def parse_postgres_server_version(value: str | int) -> PostgresVersion | None:
        """Parse PostgreSQL's numeric ``server_version_num`` setting."""
        from vibey.infrastructure.engine.models.postgres_version import PostgresVersion

        try:
            number = int(value)
        except (TypeError, ValueError):
            return None
        if number < 100000:
            return None
        return PostgresVersion(number // 10000, number % 10000)

    @staticmethod
    def _run_command(
        argv: tuple[str, ...], *, runner: SyncCommandRunnerInterface | None = None
    ) -> PostgresCommandResult:
        """Run one fixed-argv package or service command."""
        try:
            completed = (runner or SyncCommandRunner()).run(
                argv, timeout=Postgres._COMMAND_TIMEOUT_SECONDS
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            return PostgresCommandResult(returncode=1, stderr=str(exc))
        return PostgresCommandResult(
            returncode=completed.returncode,
            stdout=completed.stdout,
            stderr=completed.stderr,
        )
